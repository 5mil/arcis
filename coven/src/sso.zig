//! sso.zig — site-wide coven sign-in for www.fizz.beer (phase 1 of docs/sso.md).
//! On a FULL coven sign-in the console also sets `__Host-coven_sso` (HttpOnly; Secure; SameSite=Lax; Path=/;
//! no Domain; 12 h absolute). The value is `v1.<b64url payload>.<b64url HMAC-SHA256>`; payload is
//! `user|iat|exp|epoch|nonce`. The HMAC key lives only in secrets/sso-key (600, generated on first use, never
//! printed or logged). Other apps never verify locally: they call GET /coven/api/sso/introspect with the cookie
//! (old VPS: http://127.0.0.1:18090, new VPS: http://127.0.0.1:8070), which re-checks the user table every time.
//! Revocation: a per-user epoch in secrets/sso-epochs ("user epoch" lines). Disable, delete, password change or
//! reset, TOTP reset/enroll/disable, requiring TOTP, and logout bump the epoch, so every site token of that user
//! dies at once (console sessions are dropped by auth.zig as before).
const std = @import("std");
const c = std.c;
const util = @import("util.zig");
const HmacSha256 = std.crypto.auth.hmac.sha2.HmacSha256;
const b64 = std.base64.url_safe_no_pad;

pub const COOKIE = "__Host-coven_sso";
pub const TTL: i64 = 12 * 3600;
pub const MAX_TOKEN = 256;

pub var key_path: []const u8 = "/etc/arcis/secrets/sso-key";
pub var epochs_path: []const u8 = "/etc/arcis/secrets/sso-epochs";

var mu: c.pthread_mutex_t = .{};
var key: [32]u8 = undefined;
var key_loaded = false;

fn lock() void {
    _ = c.pthread_mutex_lock(&mu);
}
fn unlock() void {
    _ = c.pthread_mutex_unlock(&mu);
}

fn loadKeyLocked() !void {
    if (key_loaded) return;
    if (util.readFileAlloc(std.heap.c_allocator, key_path, 256)) |data| {
        defer std.heap.c_allocator.free(data);
        const t = std.mem.trim(u8, data, " \r\n\t");
        if (t.len == 64) {
            for (0..32) |i| key[i] = std.fmt.parseInt(u8, t[2 * i .. 2 * i + 2], 16) catch return error.BadKey;
            key_loaded = true;
            return;
        }
        return error.BadKey;
    } else |_| {}
    var raw: [32]u8 = undefined;
    util.randomBytes(&raw);
    var hex: [65]u8 = undefined;
    _ = util.hexEncode(&raw, hex[0..64]);
    hex[64] = '\n';
    try util.writeFileAtomic(key_path, &hex, 0o600);
    key = raw;
    key_loaded = true;
}

// ---------------------------------------------------------------- epochs
fn readEpochs(buf: []u8) []const u8 {
    const data = util.readFileAlloc(std.heap.c_allocator, epochs_path, 32768) catch return buf[0..0];
    defer std.heap.c_allocator.free(data);
    const n = @min(data.len, buf.len);
    @memcpy(buf[0..n], data[0..n]);
    return buf[0..n];
}

fn epochIn(data: []const u8, name: []const u8) u64 {
    var it = std.mem.splitScalar(u8, data, '\n');
    while (it.next()) |line| {
        var f = std.mem.splitScalar(u8, line, ' ');
        const n = f.next() orelse continue;
        const e = f.next() orelse continue;
        if (std.mem.eql(u8, n, name)) return std.fmt.parseInt(u64, e, 10) catch 0;
    }
    return 0;
}

pub fn epochOf(name: []const u8) u64 {
    lock();
    defer unlock();
    var buf: [32768]u8 = undefined;
    return epochIn(readEpochs(&buf), name);
}

/// Bump the user's epoch: every outstanding site token for that user stops working at the next introspect.
/// Safe to call with auth's lock held (separate mutex, no calls back into auth).
pub fn bump(name: []const u8) void {
    if (!util.validName(name, 31)) return;
    lock();
    defer unlock();
    var buf: [32768]u8 = undefined;
    const data = readEpochs(&buf);
    const cur = epochIn(data, name);
    var out: [33024]u8 = undefined;
    var w: usize = 0;
    var it = std.mem.splitScalar(u8, data, '\n');
    while (it.next()) |line| {
        if (line.len == 0) continue;
        var f = std.mem.splitScalar(u8, line, ' ');
        const n = f.next() orelse continue;
        if (std.mem.eql(u8, n, name)) continue;
        if (w + line.len + 1 > out.len - 64) break;
        @memcpy(out[w .. w + line.len], line);
        out[w + line.len] = '\n';
        w += line.len + 1;
    }
    const l = std.fmt.bufPrint(out[w..], "{s} {d}\n", .{ name, cur + 1 }) catch return;
    w += l.len;
    util.writeFileAtomic(epochs_path, out[0..w], 0o600) catch |e| std.log.err("sso epoch write failed: {s}", .{@errorName(e)});
}

// ---------------------------------------------------------------- tokens
fn mac(payload_b64: []const u8, out: *[HmacSha256.mac_length]u8) void {
    var h = HmacSha256.init(&key);
    h.update("coven-sso-v1.");
    h.update(payload_b64);
    h.final(out);
}

/// Mint a fresh 12 h token for `name` at its current epoch. Returns the cookie value (fits in MAX_TOKEN).
pub fn mint(name: []const u8, out: *[MAX_TOKEN]u8) ![]const u8 {
    if (!util.validName(name, 31)) return error.BadName;
    const ep = epochOf(name);
    lock();
    defer unlock();
    try loadKeyLocked();
    var nonce: [8]u8 = undefined;
    util.randomBytes(&nonce);
    var nh: [16]u8 = undefined;
    const t = util.now();
    var pb: [128]u8 = undefined;
    const payload = try std.fmt.bufPrint(&pb, "{s}|{d}|{d}|{d}|{s}", .{ name, t, t + TTL, ep, util.hexEncode(&nonce, &nh) });
    var p64: [176]u8 = undefined;
    const pe = b64.Encoder.encode(&p64, payload);
    var m: [HmacSha256.mac_length]u8 = undefined;
    mac(pe, &m);
    var m64: [48]u8 = undefined;
    const me = b64.Encoder.encode(&m64, &m);
    return std.fmt.bufPrint(out, "v1.{s}.{s}", .{ pe, me });
}

pub const Claims = struct { user: [32]u8 = undefined, user_len: u8 = 0, iat: i64 = 0, exp: i64 = 0, epoch: u64 = 0 };

/// Verify signature, expiry and epoch (not the user table; auth.ssoUser does that).
pub fn verify(tok: []const u8) ?Claims {
    if (tok.len < 8 or tok.len > MAX_TOKEN or !std.mem.startsWith(u8, tok, "v1.")) return null;
    const rest = tok[3..];
    const dot = std.mem.indexOfScalar(u8, rest, '.') orelse return null;
    const pe = rest[0..dot];
    const me = rest[dot + 1 ..];
    var m: [HmacSha256.mac_length]u8 = undefined;
    {
        lock();
        defer unlock();
        loadKeyLocked() catch return null;
        mac(pe, &m);
    }
    var got: [HmacSha256.mac_length]u8 = undefined;
    const gl = b64.Decoder.calcSizeForSlice(me) catch return null;
    if (gl != got.len) return null;
    b64.Decoder.decode(&got, me) catch return null;
    if (!util.ctEq(&got, &m)) return null;
    var pb: [128]u8 = undefined;
    const pl = b64.Decoder.calcSizeForSlice(pe) catch return null;
    if (pl > pb.len) return null;
    b64.Decoder.decode(pb[0..pl], pe) catch return null;
    var f = std.mem.splitScalar(u8, pb[0..pl], '|');
    const name = f.next() orelse return null;
    const iat = std.fmt.parseInt(i64, f.next() orelse return null, 10) catch return null;
    const exp = std.fmt.parseInt(i64, f.next() orelse return null, 10) catch return null;
    const ep = std.fmt.parseInt(u64, f.next() orelse return null, 10) catch return null;
    if (!util.validName(name, 31)) return null;
    const t = util.now();
    if (exp <= t or exp - iat > TTL or iat > t + 60) return null;
    if (ep != epochOf(name)) return null;
    var cl = Claims{ .iat = iat, .exp = exp, .epoch = ep };
    @memcpy(cl.user[0..name.len], name);
    cl.user_len = @intCast(name.len);
    return cl;
}

pub fn setCookie(a: std.mem.Allocator, tok: ?[]const u8) ![]const u8 {
    if (tok) |t| return std.fmt.allocPrint(a, "Set-Cookie: {s}={s}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age={d}\r\n", .{ COOKIE, t, TTL });
    return std.fmt.allocPrint(a, "Set-Cookie: {s}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0\r\n", .{COOKIE});
}

test "sso mint/verify/epoch" {
    var tmpb: [64]u8 = undefined;
    const pid = c.getpid();
    key_path = try std.fmt.bufPrint(tmpb[0..32], "/tmp/coven-sso-key-{d}", .{pid});
    epochs_path = try std.fmt.bufPrint(tmpb[32..], "/tmp/coven-sso-ep-{d}", .{pid});
    var kz: [40]u8 = undefined;
    var ez: [40]u8 = undefined;
    defer _ = c.unlink(@ptrCast((std.fmt.bufPrintZ(&kz, "{s}", .{key_path}) catch unreachable).ptr));
    defer _ = c.unlink(@ptrCast((std.fmt.bufPrintZ(&ez, "{s}", .{epochs_path}) catch unreachable).ptr));
    var ob: [MAX_TOKEN]u8 = undefined;
    const t = try mint("test_a", &ob);
    var copy: [MAX_TOKEN]u8 = undefined;
    @memcpy(copy[0..t.len], t);
    const tok = copy[0..t.len];
    const cl = verify(tok) orelse return error.TestFailed;
    try std.testing.expectEqualStrings("test_a", cl.user[0..cl.user_len]);
    // tamper: flip one payload char
    var bad: [MAX_TOKEN]u8 = undefined;
    @memcpy(bad[0..tok.len], tok);
    bad[4] = if (bad[4] == 'A') 'B' else 'A';
    try std.testing.expect(verify(bad[0..tok.len]) == null);
    bump("test_b");
    try std.testing.expect(verify(tok) != null); // other user's bump does not matter
    bump("test_a");
    try std.testing.expect(verify(tok) == null);
    try std.testing.expectEqual(@as(u64, 1), epochOf("test_a"));
    const t2 = try mint("test_a", &ob);
    try std.testing.expect(verify(t2) != null);
}
