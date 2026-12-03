//! auth.zig — coven admin accounts: argon2id hashes, forced first-login password change,
//! TOTP (RFC 6238) enrollment (skippable when totp_optional), cookie sessions with CSRF
//! tokens, per-user/IP lockout.
//! Follows the Arcis performers.zig patterns (digest-only session storage, constant-time
//! compares, dummy hash for unknown users), extended with TOTP and staged sessions.
//! totp_optional is per-account (default true) so members can also skip or enroll later.
const std = @import("std");
const c = std.c;
const util = @import("util.zig");
const sso = @import("sso.zig");
const Allocator = std.mem.Allocator;
const argon2 = std.crypto.pwhash.argon2;
const HmacSha1 = std.crypto.auth.hmac.HmacSha1;
const Sha256 = std.crypto.hash.sha2.Sha256;

pub const COOKIE = "coven_sid";
pub const MAX_USERS = 64;
pub const MAX_DISPLAY = 48;
const FILE_MAX = 65536;
pub const MAX_SESSIONS = 64;
pub const IDLE_TTL: i64 = 30 * 60;
pub const ABS_TTL: i64 = 8 * 3600;
pub const STAGE_TTL: i64 = 10 * 60;
pub const MIN_PW = 12;

pub var io: std.Io = undefined;
pub var users_path: []const u8 = "/etc/arcis/secrets/users.db";
pub var secrets_dir: []const u8 = "/opt/coven/secrets";

const params = argon2.Params{ .t = 3, .m = 32768, .p = 1 };

pub const Stage = enum { change_password, enroll_totp, full };
pub const Role = enum { admin, member };

const User = struct {
    name: [32]u8 = undefined,
    name_len: u8 = 0,
    hash: [128]u8 = undefined,
    hash_len: u8 = 0,
    must_change: bool = true,
    totp: [20]u8 = undefined,
    has_totp: bool = false,
    totp_optional: bool = true,
    last_step: i64 = 0,
    role: Role = .admin,
    enabled: bool = true,
    display: [MAX_DISPLAY]u8 = undefined,
    display_len: u8 = 0,
    created: i64 = 0,
    fn displayS(u: *const User) []const u8 {
        return u.display[0..u.display_len];
    }
    fn nameS(u: *const User) []const u8 {
        return u.name[0..u.name_len];
    }
    fn hashS(u: *const User) []const u8 {
        return u.hash[0..u.hash_len];
    }
};

pub const Session = struct {
    used: bool = false,
    digest: [32]u8 = undefined,
    user: [32]u8 = undefined,
    user_len: u8 = 0,
    stage: Stage = .change_password,
    created: i64 = 0,
    last: i64 = 0,
    csrf: [64]u8 = undefined,
    pending: [20]u8 = undefined,
    has_pending: bool = false,
    pub fn userS(s: *const Session) []const u8 {
        return s.user[0..s.user_len];
    }
};

const Lock = struct { key: [80]u8 = undefined, key_len: u8 = 0, fails: u32 = 0, until: i64 = 0, last: i64 = 0 };

var mu: c.pthread_mutex_t = .{};
var users: [MAX_USERS]User = undefined;
var n_users: usize = 0;
var sessions: [MAX_SESSIONS]Session = [_]Session{.{}} ** MAX_SESSIONS;
var locks: [256]Lock = [_]Lock{.{}} ** 256;
var file_snapshot: [FILE_MAX]u8 = undefined;
var persist_buf: [FILE_MAX]u8 = undefined;
var file_snapshot_len: usize = 0;

fn lock() void {
    _ = c.pthread_mutex_lock(&mu);
}
fn unlock() void {
    _ = c.pthread_mutex_unlock(&mu);
}

// ---------------------------------------------------------------- base32 / TOTP
const B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
pub fn base32(src: []const u8, out: []u8) []const u8 {
    var bits: u32 = 0;
    var nbits: u5 = 0;
    var o: usize = 0;
    for (src) |b| {
        bits = (bits << 8) | b;
        nbits += 8;
        while (nbits >= 5) {
            nbits -= 5;
            out[o] = B32[(bits >> nbits) & 31];
            o += 1;
        }
    }
    if (nbits > 0) {
        out[o] = B32[(bits << (5 - nbits)) & 31];
        o += 1;
    }
    return out[0..o];
}
fn base32Decode(s: []const u8, out: []u8) ?[]const u8 {
    var bits: u32 = 0;
    var nbits: u5 = 0;
    var o: usize = 0;
    for (s) |ch| {
        const v = std.mem.indexOfScalar(u8, B32, std.ascii.toUpper(ch)) orelse return null;
        bits = (bits << 5) | @as(u32, @intCast(v));
        nbits += 5;
        if (nbits >= 8) {
            nbits -= 8;
            if (o >= out.len) return null;
            out[o] = @truncate(bits >> nbits);
            o += 1;
        }
    }
    return out[0..o];
}

pub fn totpAt(secret: []const u8, step: i64) u32 {
    var msg: [8]u8 = undefined;
    std.mem.writeInt(u64, &msg, @intCast(step), .big);
    var mac: [HmacSha1.mac_length]u8 = undefined;
    HmacSha1.create(&mac, &msg, secret);
    const off = mac[19] & 0x0f;
    const bin = (@as(u32, mac[off] & 0x7f) << 24) | (@as(u32, mac[off + 1]) << 16) | (@as(u32, mac[off + 2]) << 8) | mac[off + 3];
    return bin % 1_000_000;
}

/// Returns the matching step (window ±1) or null.
fn totpCheck(secret: []const u8, code: []const u8, after_step: i64) ?i64 {
    const trimmed = std.mem.trim(u8, code, " ");
    if (trimmed.len != 6) return null;
    const want = std.fmt.parseInt(u32, trimmed, 10) catch return null;
    const step = @divFloor(util.now(), 30);
    var found: ?i64 = null;
    var s = step - 1;
    while (s <= step + 1) : (s += 1) {
        // evaluate all candidates (no early exit) to keep timing flat
        if (totpAt(secret, s) == want and s > after_step) found = s;
    }
    return found;
}

// ---------------------------------------------------------------- file format
// name|argon2-hash|must_change(0/1)|totp-base32 or -|last_step|totp_optional(0/1, default 1)
//   |role(admin/member, default admin)|enabled(0/1, default 1)|created(unix, default 0)|display name (rest of line)
// Lines with only the first 6 fields (older files) load as enabled admins, so fivemil_ keeps working unchanged.
fn parseUsers(data: []const u8) void {
    n_users = 0;
    var it = std.mem.splitScalar(u8, data, '\n');
    while (it.next()) |raw| {
        const line = std.mem.trim(u8, raw, " \r\t");
        if (line.len == 0 or line[0] == '#') continue;
        var f = std.mem.splitScalar(u8, line, '|');
        const name = f.next() orelse continue;
        const hash = f.next() orelse continue;
        const mc = f.next() orelse "1";
        const tot = f.next() orelse "-";
        const ls = f.next() orelse "0";
        const opt = f.next() orelse "1";
        const role = f.next() orelse "admin";
        const en = f.next() orelse "1";
        const cr = f.next() orelse "0";
        const disp = f.rest();
        if (!util.validName(name, 31) or hash.len > 127 or n_users >= MAX_USERS) continue;
        var u = User{};
        @memcpy(u.name[0..name.len], name);
        u.name_len = @intCast(name.len);
        @memcpy(u.hash[0..hash.len], hash);
        u.hash_len = @intCast(hash.len);
        u.must_change = !std.mem.eql(u8, mc, "0");
        if (!std.mem.eql(u8, tot, "-")) {
            if (base32Decode(tot, &u.totp)) |d| u.has_totp = d.len == 20;
        }
        u.last_step = std.fmt.parseInt(i64, ls, 10) catch 0;
        u.totp_optional = !std.mem.eql(u8, opt, "0");
        u.role = if (std.mem.eql(u8, role, "member")) .member else .admin;
        u.enabled = !std.mem.eql(u8, en, "0");
        u.created = std.fmt.parseInt(i64, cr, 10) catch 0;
        if (validDisplay(disp)) {
            @memcpy(u.display[0..disp.len], disp);
            u.display_len = @intCast(disp.len);
        }
        users[n_users] = u;
        n_users += 1;
    }
}

fn serialize(buf: []u8) ![]const u8 {
    var w: usize = 0;
    for (users[0..n_users]) |*u| {
        var b32: [40]u8 = undefined;
        const t = if (u.has_totp) base32(&u.totp, &b32) else "-";
        const line = if (u.role == .admin and u.enabled and u.display_len == 0 and u.created == 0)
            // unchanged legacy 6-field line (fivemil_ and admin test accounts)
            try std.fmt.bufPrint(buf[w..], "{s}|{s}|{d}|{s}|{d}|{d}\n", .{ u.nameS(), u.hashS(), @intFromBool(u.must_change), t, u.last_step, @intFromBool(u.totp_optional) })
        else
            try std.fmt.bufPrint(buf[w..], "{s}|{s}|{d}|{s}|{d}|{d}|{s}|{d}|{d}|{s}\n", .{ u.nameS(), u.hashS(), @intFromBool(u.must_change), t, u.last_step, @intFromBool(u.totp_optional), @tagName(u.role), @intFromBool(u.enabled), u.created, u.displayS() });
        w += line.len;
    }
    return buf[0..w];
}

fn persistLocked() !void {
    const data = try serialize(&persist_buf);
    try util.writeFileAtomic(users_path, data, 0o600);
    @memcpy(file_snapshot[0..data.len], data);
    file_snapshot_len = data.len;
}

/// Reload when the file changed outside this process (CLI reset). Drops all sessions.
fn refreshLocked() void {
    const data = util.readFileAlloc(std.heap.c_allocator, users_path, FILE_MAX) catch return;
    defer std.heap.c_allocator.free(data);
    if (data.len == file_snapshot_len and std.mem.eql(u8, data, file_snapshot[0..file_snapshot_len])) return;
    const first = file_snapshot_len == 0 and n_users == 0;
    parseUsers(data);
    @memcpy(file_snapshot[0..data.len], data);
    file_snapshot_len = data.len;
    if (!first) {
        for (&sessions) |*s| s.used = false;
        std.log.info("users file changed on disk; all sessions dropped", .{});
    }
}

pub fn load() void {
    lock();
    defer unlock();
    refreshLocked();
}

/// Display names: 0-48 printable ASCII, no '|' (field separator), no control chars.
pub fn validDisplay(s: []const u8) bool {
    if (s.len > MAX_DISPLAY) return false;
    for (s) |ch| if (ch < 0x20 or ch > 0x7e or ch == '|') return false;
    return true;
}

fn findUser(name: []const u8) ?*User {
    for (users[0..n_users]) |*u| if (std.mem.eql(u8, u.nameS(), name)) return u;
    return null;
}

fn hashPassword(pw: []const u8, out: *[128]u8) ![]const u8 {
    return argon2.strHash(pw, .{ .allocator = std.heap.c_allocator, .params = params }, out, io);
}
fn verifyPassword(hash: []const u8, pw: []const u8) bool {
    argon2.strVerify(hash, pw, .{ .allocator = std.heap.c_allocator }, io) catch return false;
    return true;
}
var dummy_buf: [128]u8 = undefined;
var dummy_len: usize = 0;
fn dummyHash() []const u8 {
    if (dummy_len == 0) {
        const h = hashPassword("coven-dummy-password-for-timing", &dummy_buf) catch return "";
        dummy_len = h.len;
    }
    return dummy_buf[0..dummy_len];
}

// ---------------------------------------------------------------- lockout
fn lockFor(key: []const u8, create: bool) ?*Lock {
    var free_i: ?usize = null;
    var oldest: usize = 0;
    for (&locks, 0..) |*l, i| {
        if (l.key_len > 0 and std.mem.eql(u8, l.key[0..l.key_len], key)) return l;
        if (l.key_len == 0 and free_i == null) free_i = i;
        if (l.last < locks[oldest].last) oldest = i;
    }
    if (!create) return null;
    const i = free_i orelse oldest;
    locks[i] = .{};
    const k = key[0..@min(key.len, 80)];
    @memcpy(locks[i].key[0..k.len], k);
    locks[i].key_len = @intCast(k.len);
    return &locks[i];
}
fn remaining(key: []const u8) i64 {
    const l = lockFor(key, false) orelse return 0;
    const r = l.until - util.now();
    return if (r > 0) r else 0;
}
fn fail(key: []const u8) void {
    const l = lockFor(key, true).?;
    const t = util.now();
    if (t - l.last > 3600) l.fails = 0; // decay after an hour of quiet
    l.fails += 1;
    l.last = t;
    if (l.fails >= 5) {
        const exp: u6 = @intCast(@min(l.fails - 5, 6));
        l.until = t + @min(@as(i64, 60) << exp, 3600);
    }
}
fn clearKey(key: []const u8) void {
    if (lockFor(key, false)) |l| l.* = .{};
}

// ---------------------------------------------------------------- sessions
fn digestOf(tok_hex: []const u8) [32]u8 {
    var d: [32]u8 = undefined;
    Sha256.hash(tok_hex, &d, .{});
    return d;
}

pub fn cookieValue(cookie_header: []const u8, name: []const u8) ?[]const u8 {
    var it = std.mem.splitScalar(u8, cookie_header, ';');
    while (it.next()) |part| {
        const p = std.mem.trim(u8, part, " ");
        if (p.len > name.len and std.mem.startsWith(u8, p, name) and p[name.len] == '=') return p[name.len + 1 ..];
    }
    return null;
}

fn findSessionLocked(cookie_header: ?[]const u8) ?*Session {
    const ch = cookie_header orelse return null;
    const tok = cookieValue(ch, COOKIE) orelse return null;
    if (tok.len != 64) return null;
    const d = digestOf(tok);
    const t = util.now();
    for (&sessions) |*s| {
        if (!s.used) continue;
        if (!util.ctEq(&s.digest, &d)) continue;
        const ttl_idle: i64 = if (s.stage == .full) IDLE_TTL else STAGE_TTL;
        if (t - s.last > ttl_idle or t - s.created > ABS_TTL or !userActive(s.userS())) {
            s.used = false;
            return null;
        }
        return s;
    }
    return null;
}

fn userActive(name: []const u8) bool {
    const u = findUser(name) orelse return false;
    return u.enabled;
}

pub const SessionView = struct { user: [32]u8, user_len: u8, stage: Stage, csrf: [64]u8, expires_in: i64, has_totp: bool = false, totp_optional: bool = true, role: Role = .member, display: [MAX_DISPLAY]u8 = undefined, display_len: u8 = 0 };

/// Look up (and touch) a session; returns a copy so callers don't hold the lock.
pub fn session(cookie_header: ?[]const u8) ?SessionView {
    lock();
    defer unlock();
    refreshLocked();
    const s = findSessionLocked(cookie_header) orelse return null;
    s.last = util.now();
    const ttl_idle: i64 = if (s.stage == .full) IDLE_TTL else STAGE_TTL;
    const u = findUser(s.userS());
    return .{
        .user = s.user,
        .user_len = s.user_len,
        .stage = s.stage,
        .csrf = s.csrf,
        .expires_in = ttl_idle,
        .has_totp = if (u) |usr| usr.has_totp else false,
        .totp_optional = if (u) |usr| usr.totp_optional else true,
        // role is re-read from the users table on every request (never cached in the session)
        .role = if (u) |usr| usr.role else .member,
        .display = if (u) |usr| usr.display else undefined,
        .display_len = if (u) |usr| usr.display_len else 0,
    };
}

fn newSessionLocked(name: []const u8, stage: Stage, tok_out: *[64]u8) void {
    var raw: [32]u8 = undefined;
    util.randomBytes(&raw);
    _ = util.hexEncode(&raw, tok_out);
    var slot: *Session = &sessions[0];
    for (&sessions) |*s| {
        if (!s.used) {
            slot = s;
            break;
        }
        if (s.last < slot.last) slot = s;
    }
    slot.* = .{ .used = true, .digest = digestOf(tok_out), .stage = stage, .created = util.now(), .last = util.now() };
    @memcpy(slot.user[0..name.len], name);
    slot.user_len = @intCast(name.len);
    var craw: [32]u8 = undefined;
    util.randomBytes(&craw);
    _ = util.hexEncode(&craw, &slot.csrf);
}

pub fn logout(cookie_header: ?[]const u8) void {
    lock();
    defer unlock();
    if (findSessionLocked(cookie_header)) |s| {
        s.used = false;
        // signing out of the console also signs this user out of the rest of www.fizz.beer (all devices)
        sso.bump(s.userS());
    }
}

/// Site SSO view of a user: only enabled accounts that have finished sign-in requirements (password changed;
/// authenticator enrolled when the account requires one). Re-read from users.db on every call.
pub const SsoUser = struct { role: Role, display: [MAX_DISPLAY]u8 = undefined, display_len: u8 = 0 };
pub fn ssoUser(name: []const u8) ?SsoUser {
    lock();
    defer unlock();
    refreshLocked();
    const u = findUser(name) orelse return null;
    if (!u.enabled or u.must_change) return null;
    if (!u.totp_optional and !u.has_totp) return null;
    return .{ .role = u.role, .display = u.display, .display_len = u.display_len };
}

/// Security event for `name` (password/TOTP/enable/role-gate change, delete): drop console sessions (except `keep`)
/// and bump the site SSO epoch so every __Host-coven_sso token of that user dies too. Callers that keep a
/// session (password change, TOTP enroll/disable) re-issue a fresh SSO cookie in main.zig.
fn dropUserSessionsExcept(name: []const u8, keep: ?*Session) void {
    sso.bump(name);
    for (&sessions) |*s| {
        if (s.used and s != keep and std.mem.eql(u8, s.userS(), name)) s.used = false;
    }
}

// ---------------------------------------------------------------- login flow
pub const LoginOut = struct {
    status: u16,
    msg: []const u8,
    stage: ?Stage = null,
    token: [64]u8 = undefined,
    retry_after: i64 = 0,
};

pub fn login(name: []const u8, pw: []const u8, code: []const u8, ip: []const u8) LoginOut {
    var ukb: [80]u8 = undefined;
    var ikb: [80]u8 = undefined;
    const uk = std.fmt.bufPrint(&ukb, "u:{s}", .{name[0..@min(name.len, 40)]}) catch "u:?";
    const ik = std.fmt.bufPrint(&ikb, "i:{s}", .{ip[0..@min(ip.len, 60)]}) catch "i:?";

    lock();
    refreshLocked();
    const r = @max(remaining(uk), remaining(ik));
    var hash_copy: [128]u8 = undefined;
    var hash_len: usize = 0;
    var known = false;
    if (findUser(name)) |u| {
        known = true;
        @memcpy(hash_copy[0..u.hash_len], u.hashS());
        hash_len = u.hash_len;
    }
    unlock();
    if (r > 0) return .{ .status = 429, .msg = "too many attempts; try again later", .retry_after = r };
    if (pw.len == 0 or pw.len > 256 or name.len == 0 or name.len > 64) {
        lock();
        fail(ik);
        unlock();
        return .{ .status = 401, .msg = "invalid credentials or code" };
    }
    // Slow hash verify happens outside the lock.
    const ok_pw = if (known) verifyPassword(hash_copy[0..hash_len], pw) else blk: {
        _ = verifyPassword(dummyHash(), pw);
        break :blk false;
    };

    lock();
    defer unlock();
    const u = findUser(name);
    if (!ok_pw or u == null) {
        fail(uk);
        fail(ik);
        return .{ .status = 401, .msg = "invalid credentials or code" };
    }
    const user = u.?;
    if (!user.enabled) {
        fail(uk);
        fail(ik);
        return .{ .status = 401, .msg = "invalid credentials or code" };
    }
    if (user.has_totp) {
        const trimmed = std.mem.trim(u8, code, " ");
        if (trimmed.len == 0) {
            // Password was correct; ask for the code. Do not count this as a failed guess.
            return .{ .status = 401, .msg = "authenticator code required" };
        }
        const step = totpCheck(&user.totp, trimmed, user.last_step) orelse {
            fail(uk);
            fail(ik);
            return .{ .status = 401, .msg = "invalid credentials or code" };
        };
        user.last_step = step;
        persistLocked() catch {};
    }
    clearKey(uk);
    clearKey(ik);
    const stage: Stage = if (user.must_change) .change_password else if (!user.has_totp and !user.totp_optional) .enroll_totp else .full;
    var out = LoginOut{ .status = 200, .msg = "ok", .stage = stage };
    newSessionLocked(user.nameS(), stage, &out.token);
    return out;
}

pub const ChangeOut = struct { status: u16, msg: []const u8, stage: ?Stage = null };

pub fn changePassword(cookie_header: ?[]const u8, current: []const u8, new_pw: []const u8) ChangeOut {
    if (new_pw.len < MIN_PW or new_pw.len > 256) return .{ .status = 400, .msg = "new password must be 12-256 characters" };
    if (std.mem.eql(u8, current, new_pw)) return .{ .status = 400, .msg = "new password must differ from the current one" };
    var name_buf: [32]u8 = undefined;
    var name_len: usize = 0;
    var hash_copy: [128]u8 = undefined;
    var hash_len: usize = 0;
    {
        lock();
        defer unlock();
        const s = findSessionLocked(cookie_header) orelse return .{ .status = 401, .msg = "sign in required" };
        const u = findUser(s.userS()) orelse return .{ .status = 401, .msg = "sign in required" };
        @memcpy(name_buf[0..u.name_len], u.nameS());
        name_len = u.name_len;
        @memcpy(hash_copy[0..u.hash_len], u.hashS());
        hash_len = u.hash_len;
    }
    if (!verifyPassword(hash_copy[0..hash_len], current)) return .{ .status = 403, .msg = "current password is wrong" };
    var nh: [128]u8 = undefined;
    const h = hashPassword(new_pw, &nh) catch return .{ .status = 500, .msg = "hash failed" };
    lock();
    defer unlock();
    const s = findSessionLocked(cookie_header) orelse return .{ .status = 401, .msg = "sign in required" };
    const u = findUser(name_buf[0..name_len]) orelse return .{ .status = 401, .msg = "sign in required" };
    @memcpy(u.hash[0..h.len], h);
    u.hash_len = @intCast(h.len);
    u.must_change = false;
    persistLocked() catch return .{ .status = 500, .msg = "could not save" };
    dropUserSessionsExcept(u.nameS(), s);
    // first sign-in continues to (skippable) enrollment; a signed-in user changing it from Account stays signed in
    s.stage = if (u.has_totp or s.stage == .full) .full else .enroll_totp;
    s.last = util.now();
    return .{ .status = 200, .msg = "password changed", .stage = s.stage };
}

pub const TotpSetup = struct { status: u16, secret_b32: [40]u8 = undefined, secret_len: usize = 0, user: [32]u8 = undefined, user_len: usize = 0 };

pub fn totpSetup(cookie_header: ?[]const u8) TotpSetup {
    lock();
    defer unlock();
    const s = findSessionLocked(cookie_header) orelse return .{ .status = 401 };
    const u = findUser(s.userS()) orelse return .{ .status = 401 };
    if (u.has_totp) return .{ .status = 409 };
    if (s.stage != .enroll_totp and s.stage != .full) return .{ .status = 409 };
    if (!s.has_pending) {
        util.randomBytes(&s.pending);
        s.has_pending = true;
    }
    var out = TotpSetup{ .status = 200 };
    out.secret_len = base32(&s.pending, &out.secret_b32).len;
    @memcpy(out.user[0..s.user_len], s.userS());
    out.user_len = s.user_len;
    return out;
}

pub fn totpConfirm(cookie_header: ?[]const u8, code: []const u8) ChangeOut {
    lock();
    defer unlock();
    const s = findSessionLocked(cookie_header) orelse return .{ .status = 401, .msg = "sign in required" };
    if (!s.has_pending or (s.stage != .enroll_totp and s.stage != .full)) return .{ .status = 409, .msg = "no enrollment in progress" };
    const u = findUser(s.userS()) orelse return .{ .status = 401, .msg = "sign in required" };
    if (u.has_totp) return .{ .status = 409, .msg = "authenticator is already enrolled" };
    const step = totpCheck(&s.pending, code, 0) orelse return .{ .status = 400, .msg = "code did not match; check the time on your phone and try again" };
    u.totp = s.pending;
    u.has_totp = true;
    u.last_step = step;
    persistLocked() catch return .{ .status = 500, .msg = "could not save" };
    s.has_pending = false;
    s.stage = .full;
    dropUserSessionsExcept(u.nameS(), s);
    return .{ .status = 200, .msg = "authenticator enrolled", .stage = .full };
}

pub fn totpSkip(cookie_header: ?[]const u8) ChangeOut {
    lock();
    defer unlock();
    const s = findSessionLocked(cookie_header) orelse return .{ .status = 401, .msg = "sign in required" };
    if (s.stage != .enroll_totp) return .{ .status = 409, .msg = "authenticator enrollment is not open for this session" };
    const u = findUser(s.userS()) orelse return .{ .status = 401, .msg = "sign in required" };
    if (u.has_totp) return .{ .status = 409, .msg = "authenticator is already enrolled" };
    if (!u.totp_optional) return .{ .status = 403, .msg = "authenticator setup is required for this account" };
    s.has_pending = false;
    s.stage = .full;
    s.last = util.now();
    return .{ .status = 200, .msg = "totp skipped", .stage = .full };
}

pub fn totpDisable(cookie_header: ?[]const u8, password: []const u8, code: []const u8) ChangeOut {
    var name_buf: [32]u8 = undefined;
    var name_len: usize = 0;
    var hash_copy: [128]u8 = undefined;
    var hash_len: usize = 0;
    var secret: [20]u8 = undefined;
    var last_step: i64 = 0;
    {
        lock();
        defer unlock();
        const s = findSessionLocked(cookie_header) orelse return .{ .status = 401, .msg = "sign in required" };
        if (s.stage != .full) return .{ .status = 403, .msg = "finish sign-in first (password change / authenticator)" };
        const u = findUser(s.userS()) orelse return .{ .status = 401, .msg = "sign in required" };
        if (!u.has_totp) return .{ .status = 409, .msg = "authenticator is not enrolled" };
        if (!u.totp_optional) return .{ .status = 403, .msg = "authenticator is required for this account" };
        @memcpy(name_buf[0..u.name_len], u.nameS());
        name_len = u.name_len;
        @memcpy(hash_copy[0..u.hash_len], u.hashS());
        hash_len = u.hash_len;
        secret = u.totp;
        last_step = u.last_step;
    }
    if (!verifyPassword(hash_copy[0..hash_len], password)) return .{ .status = 403, .msg = "current password is wrong" };
    _ = totpCheck(&secret, code, last_step) orelse return .{ .status = 400, .msg = "code did not match; check the time on your phone and try again" };
    lock();
    defer unlock();
    const s = findSessionLocked(cookie_header) orelse return .{ .status = 401, .msg = "sign in required" };
    const u = findUser(name_buf[0..name_len]) orelse return .{ .status = 401, .msg = "sign in required" };
    if (!u.has_totp) return .{ .status = 409, .msg = "authenticator is not enrolled" };
    u.has_totp = false;
    u.last_step = 0;
    persistLocked() catch return .{ .status = 500, .msg = "could not save" };
    s.has_pending = false;
    dropUserSessionsExcept(u.nameS(), s);
    return .{ .status = 200, .msg = "totp disabled", .stage = .full };
}

// ---------------------------------------------------------------- member center (admin-only callers)
// Every function here only touches role=member accounts; admin accounts (fivemil_ and admin test accounts)
// are managed with coven-admin.sh on the server. Generated passwords are returned to the caller exactly once
// (shown once in the admin's browser / CLI stdout) and are never written anywhere in plaintext.
pub const MemberOut = struct { status: u16, msg: []const u8, pw: [24]u8 = undefined, has_pw: bool = false };

pub fn roleOf(name: []const u8) ?Role {
    lock();
    defer unlock();
    refreshLocked();
    const u = findUser(name) orelse return null;
    return u.role;
}

fn activeSessions(name: []const u8) usize {
    var n: usize = 0;
    const t = util.now();
    for (&sessions) |*s| {
        if (s.used and std.mem.eql(u8, s.userS(), name) and t - s.last <= IDLE_TTL and t - s.created <= ABS_TTL) n += 1;
    }
    return n;
}

pub fn accountsJson(a: Allocator) ![]u8 {
    lock();
    defer unlock();
    refreshLocked();
    var out: std.ArrayList(u8) = .empty;
    try out.appendSlice(a, "{\"accounts\":[");
    for (users[0..n_users], 0..) |*u, i| {
        if (i > 0) try out.append(a, ',');
        try out.print(a, "{{\"user\":\"{s}\",\"role\":\"{s}\",\"display\":", .{ u.nameS(), @tagName(u.role) });
        try util.jsonStr(&out, a, u.displayS());
        try out.print(a, ",\"enabled\":{},\"must_change\":{},\"has_totp\":{},\"totp_required\":{},\"created\":{d},\"sessions\":{d},\"manageable\":{}}}", .{ u.enabled, u.must_change, u.has_totp, !u.totp_optional, u.created, activeSessions(u.nameS()), u.role == .member });
    }
    try out.print(a, "],\"max_accounts\":{d}}}", .{MAX_USERS});
    return out.toOwnedSlice(a);
}

fn memberLocked(name: []const u8) union(enum) { ok: *User, err: MemberOut } {
    const u = findUser(name) orelse return .{ .err = .{ .status = 404, .msg = "no such account" } };
    if (u.role != .member) return .{ .err = .{ .status = 403, .msg = "admin accounts are managed with coven-admin.sh on the server, not here" } };
    return .{ .ok = u };
}

pub fn memberCreate(name: []const u8, display: []const u8, require_totp: bool) MemberOut {
    if (!util.validName(name, 31)) return .{ .status = 400, .msg = "username: 1-31 of A-Z a-z 0-9 _ - . (not starting with . or -)" };
    if (!validDisplay(display)) return .{ .status = 400, .msg = "display name: up to 48 printable characters, no |" };
    {
        lock();
        defer unlock();
        refreshLocked();
        if (findUser(name) != null) return .{ .status = 409, .msg = "that username is taken" };
        if (n_users >= MAX_USERS) return .{ .status = 409, .msg = "account limit reached" };
    }
    var out = MemberOut{ .status = 200, .msg = "member created", .has_pw = true };
    const pw = genPassword(&out.pw);
    var hb: [128]u8 = undefined;
    const h = hashPassword(pw, &hb) catch return .{ .status = 500, .msg = "hash failed" };
    lock();
    defer unlock();
    refreshLocked();
    if (findUser(name) != null) return .{ .status = 409, .msg = "that username is taken" };
    if (n_users >= MAX_USERS) return .{ .status = 409, .msg = "account limit reached" };
    var u = User{ .role = .member, .must_change = true, .totp_optional = !require_totp, .created = util.now() };
    @memcpy(u.name[0..name.len], name);
    u.name_len = @intCast(name.len);
    @memcpy(u.hash[0..h.len], h);
    u.hash_len = @intCast(h.len);
    @memcpy(u.display[0..display.len], display);
    u.display_len = @intCast(display.len);
    users[n_users] = u;
    n_users += 1;
    persistLocked() catch {
        n_users -= 1;
        return .{ .status = 500, .msg = "could not save" };
    };
    return out;
}

pub fn memberUpdate(name: []const u8, display: ?[]const u8, enabled: ?bool, require_totp: ?bool) MemberOut {
    if (display) |d| if (!validDisplay(d)) return .{ .status = 400, .msg = "display name: up to 48 printable characters, no |" };
    lock();
    defer unlock();
    refreshLocked();
    const u = switch (memberLocked(name)) {
        .ok => |x| x,
        .err => |e| return e,
    };
    var drop = false;
    if (display) |d| {
        @memcpy(u.display[0..d.len], d);
        u.display_len = @intCast(d.len);
    }
    if (enabled) |e| {
        if (u.enabled and !e) drop = true;
        u.enabled = e;
    }
    if (require_totp) |r| {
        // newly required and not enrolled: end sessions so the next sign-in goes through enrollment
        if (r and u.totp_optional and !u.has_totp) drop = true;
        u.totp_optional = !r;
    }
    persistLocked() catch return .{ .status = 500, .msg = "could not save" };
    if (drop) dropUserSessionsExcept(u.nameS(), null);
    return .{ .status = 200, .msg = "updated" };
}

pub fn memberResetPassword(name: []const u8) MemberOut {
    {
        lock();
        defer unlock();
        refreshLocked();
        switch (memberLocked(name)) {
            .ok => {},
            .err => |e| return e,
        }
    }
    var out = MemberOut{ .status = 200, .msg = "password reset; change forced at next sign-in", .has_pw = true };
    const pw = genPassword(&out.pw);
    var hb: [128]u8 = undefined;
    const h = hashPassword(pw, &hb) catch return .{ .status = 500, .msg = "hash failed" };
    lock();
    defer unlock();
    const u = switch (memberLocked(name)) {
        .ok => |x| x,
        .err => |e| return e,
    };
    @memcpy(u.hash[0..h.len], h);
    u.hash_len = @intCast(h.len);
    u.must_change = true;
    persistLocked() catch return .{ .status = 500, .msg = "could not save" };
    dropUserSessionsExcept(u.nameS(), null);
    return out;
}

pub fn memberResetTotp(name: []const u8) MemberOut {
    lock();
    defer unlock();
    refreshLocked();
    const u = switch (memberLocked(name)) {
        .ok => |x| x,
        .err => |e| return e,
    };
    u.has_totp = false;
    u.last_step = 0;
    persistLocked() catch return .{ .status = 500, .msg = "could not save" };
    dropUserSessionsExcept(u.nameS(), null);
    return .{ .status = 200, .msg = "authenticator cleared" };
}

pub fn memberDelete(name: []const u8) MemberOut {
    lock();
    defer unlock();
    refreshLocked();
    switch (memberLocked(name)) {
        .ok => {},
        .err => |e| return e,
    }
    var i: usize = 0;
    while (i < n_users) : (i += 1) {
        if (std.mem.eql(u8, users[i].nameS(), name)) {
            const saved = users[i];
            users[i] = users[n_users - 1];
            n_users -= 1;
            persistLocked() catch {
                users[n_users] = users[i];
                users[i] = saved;
                n_users += 1;
                return .{ .status = 500, .msg = "could not save" };
            };
            dropUserSessionsExcept(name, null);
            return .{ .status = 200, .msg = "deleted" };
        }
    }
    return .{ .status = 404, .msg = "no such account" };
}

/// CLI: mark a throwaway test_ account as a member (add-test test_x member).
pub fn cliSetMember(name: []const u8) !void {
    lock();
    defer unlock();
    refreshLocked();
    const u = findUser(name) orelse return error.NoSuchUser;
    u.role = .member;
    if (u.created == 0) u.created = util.now();
    try persistLocked();
}

// ---------------------------------------------------------------- CLI helpers
pub fn genPassword(out: *[24]u8) []const u8 {
    const alpha = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
    var i: usize = 0;
    while (i < out.len) {
        var b: [1]u8 = undefined;
        util.randomBytes(&b);
        if (b[0] >= 228) continue; // 228 = 4*57, unbiased
        out[i] = alpha[b[0] % alpha.len];
        i += 1;
    }
    return out;
}

fn writeInitial(name: []const u8, pw: []const u8, file: []const u8) !void {
    var pb: [512]u8 = undefined;
    const path = try std.fmt.bufPrint(&pb, "{s}/{s}", .{ secrets_dir, file });
    var tb: [32]u8 = undefined;
    var buf: [512]u8 = undefined;
    const txt = try std.fmt.bufPrint(&buf, "# Coven console initial credentials (written {s}). You must change this password at first login.\nurl: https://www.fizz.beer/coven/\nusername: {s}\npassword: {s}\n", .{ util.isoTime(&tb, util.now()), name, pw });
    try util.writeFileAtomic(path, txt, 0o600);
}

/// CLI: create or reset a user's password (must_change=1). Password goes only to the 600 file.
pub fn cliSetRandomPassword(name: []const u8, create: bool, initial_file: []const u8) !void {
    lock();
    defer unlock();
    refreshLocked();
    var u = findUser(name);
    if (u == null) {
        if (!create) return error.NoSuchUser;
        if (n_users >= MAX_USERS) return error.TooManyUsers;
        users[n_users] = User{};
        @memcpy(users[n_users].name[0..name.len], name);
        users[n_users].name_len = @intCast(name.len);
        n_users += 1;
        u = &users[n_users - 1];
    } else if (create) return error.UserExists;
    var pwb: [24]u8 = undefined;
    const pw = genPassword(&pwb);
    var hb: [128]u8 = undefined;
    const h = try hashPassword(pw, &hb);
    @memcpy(u.?.hash[0..h.len], h);
    u.?.hash_len = @intCast(h.len);
    u.?.must_change = true;
    try writeInitial(name, pw, initial_file);
    try persistLocked();
    sso.bump(name);
}

pub fn cliResetTotp(name: []const u8) !void {
    lock();
    defer unlock();
    refreshLocked();
    const u = findUser(name) orelse return error.NoSuchUser;
    u.has_totp = false;
    u.last_step = 0;
    try persistLocked();
    sso.bump(name);
}

pub fn cliDelete(name: []const u8) !void {
    lock();
    defer unlock();
    refreshLocked();
    var i: usize = 0;
    while (i < n_users) : (i += 1) {
        if (std.mem.eql(u8, users[i].nameS(), name)) {
            users[i] = users[n_users - 1];
            n_users -= 1;
            try persistLocked();
            sso.bump(name);
            return;
        }
    }
    return error.NoSuchUser;
}

pub fn cliList(a: Allocator) ![]u8 {
    lock();
    defer unlock();
    refreshLocked();
    var out: std.ArrayList(u8) = .empty;
    for (users[0..n_users]) |*u| try out.print(a, "{s}\tmust_change={s}\ttotp={s}\ttotp_optional={s}\trole={s}\tenabled={s}\n", .{ u.nameS(), if (u.must_change) "yes" else "no", if (u.has_totp) "enrolled" else "not-enrolled", if (u.totp_optional) "yes" else "no", @tagName(u.role), if (u.enabled) "yes" else "no" });
    return out.toOwnedSlice(a);
}

/// Test helper (CLI `totp-code` for throwaway test accounts only): current code for a user.
pub fn cliTotpCode(name: []const u8) !u32 {
    lock();
    defer unlock();
    refreshLocked();
    const u = findUser(name) orelse return error.NoSuchUser;
    if (!u.has_totp) return error.NotEnrolled;
    return totpAt(&u.totp, @divFloor(util.now(), 30));
}

test "totp rfc6238 sha1 vector" {
    // RFC 6238 Appendix B: secret "12345678901234567890", T=59 -> 94287082 (8 digits) -> 287082
    try std.testing.expectEqual(@as(u32, 287082), totpAt("12345678901234567890", 1));
    try std.testing.expectEqual(@as(u32, 81804), totpAt("12345678901234567890", @divFloor(1111111109, 30)));
}
test "base32 round trip" {
    var b: [40]u8 = undefined;
    const e = base32("12345678901234567890", &b);
    try std.testing.expectEqualStrings("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", e);
    var d: [20]u8 = undefined;
    try std.testing.expectEqualStrings("12345678901234567890", base32Decode(e, &d).?);
}

test "users file: legacy 6-field line stays byte-identical, member line round-trips" {
    const legacy = "fivemil_|$argon2id$v=19$m=32768,t=3,p=1$abc$def|1|-|0|1\n";
    const member = "test_m|$argon2id$v=19$m=32768,t=3,p=1$abc$def|0|-|0|0|member|0|1763500000|Test Member\n";
    var buf: [512]u8 = undefined;
    const both = legacy ++ member;
    parseUsers(both);
    try std.testing.expectEqual(@as(usize, 2), n_users);
    try std.testing.expect(users[0].role == .admin and users[0].enabled);
    try std.testing.expect(users[1].role == .member and !users[1].enabled and !users[1].totp_optional);
    try std.testing.expectEqualStrings("Test Member", users[1].displayS());
    try std.testing.expectEqualStrings(both, try serialize(&buf));
    try std.testing.expect(!validDisplay("a|b"));
    try std.testing.expect(validDisplay(""));
}

test {
    _ = sso;
}
