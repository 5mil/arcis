//! coven — Arcis admin "coven mode" console (Zig 0.16, libc sockets).
//! Loopback only (127.0.0.1:8070). Public reach: Caddy (old VPS) -> SSH tunnel -> here.
//! Usage:
//!   coven serve
//!   coven init <user>            create admin, random password -> secrets/<user>-initial.txt (600)
//!   coven reset-password <user>  new random password (forced change at next login)
//!   coven reset-totp <user>      clear authenticator (code no longer required unless enrollment is required)
//!   coven list | delete <user> | add-test <test_user> [member] | totp-code <test_user>
//!   coven member-add <user> [display] [--require-totp]     prints the initial password once (not stored)
//!   coven member-edit <user> enable|disable|require-totp|optional-totp|display <text>
//!   coven member-reset-password <user> | member-reset-totp <user> | member-delete <user>
const std = @import("std");
const c = std.c;
const util = @import("util.zig");
const http = @import("http.zig");
const auth = @import("auth.zig");
const panels = @import("panels.zig");
const sso = @import("sso.zig");
const Allocator = std.mem.Allocator;

pub const Config = struct {
    root: []const u8 = "/opt/coven",
    port: u16 = 8070,
    www: []const u8 = "/opt/coven/www",
    audit: []const u8 = "/opt/coven/data/audit.log",
};
pub var cfg: Config = .{};

const TRUSTED_ORIGINS = [_][]const u8{ "https://www.fizz.beer", "http://127.0.0.1:8070", "http://localhost:8070" };

pub const Resp = struct {
    status: u16 = 200,
    ctype: []const u8 = "application/json",
    body: []const u8 = "",
    headers: []const u8 = "", // extra raw header lines, each ending CRLF
    raw_upstream: bool = false, // proxied: headers already filtered, no CSP override
};

var active_conns = std.atomic.Value(u32).init(0);

pub fn main(init: std.process.Init) !void {
    auth.io = init.io;
    const a = init.arena.allocator();
    var args = std.process.Args.Iterator.init(init.minimal.args);
    _ = args.next();
    const cmd = args.next() orelse "serve";
    if (init.environ_map.get("COVEN_ROOT")) |r| cfg.root = try a.dupe(u8, r);
    if (init.environ_map.get("COVEN_PORT")) |p| cfg.port = try std.fmt.parseInt(u16, p, 10);
    cfg.www = try std.fmt.allocPrint(a, "{s}/www", .{cfg.root});
    cfg.audit = try std.fmt.allocPrint(a, "{s}/data/audit.log", .{cfg.root});
    auth.secrets_dir = try std.fmt.allocPrint(a, "{s}/secrets", .{cfg.root});
    auth.users_path = try std.fmt.allocPrint(a, "{s}/secrets/users.db", .{cfg.root});
    sso.key_path = try std.fmt.allocPrint(a, "{s}/secrets/sso-key", .{cfg.root});
    sso.epochs_path = try std.fmt.allocPrint(a, "{s}/secrets/sso-epochs", .{cfg.root});
    panels.root = cfg.root;

    if (std.mem.eql(u8, cmd, "serve")) return serve();
    const name = args.next() orelse "";
    if (std.mem.eql(u8, cmd, "list")) {
        const out = try auth.cliList(a);
        _ = c.write(1, out.ptr, out.len);
        return;
    }
    if (!util.validName(name, 31)) return die("usage: coven init|reset-password|reset-totp|delete|add-test|totp-code <user>");
    const is_test = std.mem.startsWith(u8, name, "test_");
    var fb: [96]u8 = undefined;
    const initial = try std.fmt.bufPrint(&fb, "{s}-initial.txt", .{name});
    if (std.mem.eql(u8, cmd, "init")) {
        auth.cliSetRandomPassword(name, true, if (std.mem.eql(u8, name, "fivemil_")) "admin-initial.txt" else initial) catch |e| return dieErr("init failed", e);
        auditCli("cli.init", name);
        say("created; initial password written to the mode-600 file in secrets/ (not printed)\n");
    } else if (std.mem.eql(u8, cmd, "add-test")) {
        if (!is_test) return die("add-test: name must start with test_");
        const as_member = if (args.next()) |r| std.mem.eql(u8, r, "member") else false;
        auth.cliSetRandomPassword(name, true, initial) catch |e| return dieErr("add-test failed", e);
        if (as_member) auth.cliSetMember(name) catch |e| return dieErr("add-test failed", e);
        auditCli(if (as_member) "cli.add-test.member" else "cli.add-test", name);
        say(if (as_member) "test member created\n" else "test user created\n");
    } else if (std.mem.eql(u8, cmd, "member-add")) {
        var disp: []const u8 = "";
        var req_totp = false;
        while (args.next()) |x| {
            if (std.mem.eql(u8, x, "--require-totp")) req_totp = true else disp = x;
        }
        const r = auth.memberCreate(name, disp, req_totp);
        auditCli("cli.member.add", name);
        if (r.status != 200) return die(r.msg);
        say("member created. Initial password (shown once, not stored; forced change at first sign-in):\n");
        say(r.pw[0..]);
        say("\n");
    } else if (std.mem.eql(u8, cmd, "member-edit")) {
        const what = args.next() orelse "";
        var r: auth.MemberOut = undefined;
        if (std.mem.eql(u8, what, "enable")) r = auth.memberUpdate(name, null, true, null) else if (std.mem.eql(u8, what, "disable")) r = auth.memberUpdate(name, null, false, null) else if (std.mem.eql(u8, what, "require-totp")) r = auth.memberUpdate(name, null, null, true) else if (std.mem.eql(u8, what, "optional-totp")) r = auth.memberUpdate(name, null, null, false) else if (std.mem.eql(u8, what, "display")) r = auth.memberUpdate(name, args.next() orelse "", null, null) else return die("member-edit <user> enable|disable|require-totp|optional-totp|display <text>");
        var db: [64]u8 = undefined;
        auditCli("cli.member.update", std.fmt.bufPrint(&db, "{s} {s}", .{ name, what }) catch name);
        if (r.status != 200) return die(r.msg);
        say("updated\n");
    } else if (std.mem.eql(u8, cmd, "member-reset-password")) {
        const r = auth.memberResetPassword(name);
        auditCli("cli.member.reset_password", name);
        if (r.status != 200) return die(r.msg);
        say("password reset. New initial password (shown once, not stored; forced change at next sign-in):\n");
        say(r.pw[0..]);
        say("\n");
    } else if (std.mem.eql(u8, cmd, "member-reset-totp")) {
        const r = auth.memberResetTotp(name);
        auditCli("cli.member.reset_totp", name);
        if (r.status != 200) return die(r.msg);
        say("authenticator cleared; sessions dropped\n");
    } else if (std.mem.eql(u8, cmd, "member-delete")) {
        const r = auth.memberDelete(name);
        if (r.status != 200) return die(r.msg);
        const purge = panels.botPurge(a, "cli", name) catch "bot purge failed";
        auditCli("cli.member.delete", name);
        say("deleted; bot data: ");
        say(purge);
        say("\n");
    } else if (std.mem.eql(u8, cmd, "reset-password")) {
        auth.cliSetRandomPassword(name, false, if (std.mem.eql(u8, name, "fivemil_")) "admin-initial.txt" else initial) catch |e| return dieErr("reset failed", e);
        auditCli("cli.reset-password", name);
        say("password reset; new initial password written to the mode-600 file in secrets/ (not printed); change forced at next login; sessions dropped\n");
    } else if (std.mem.eql(u8, cmd, "reset-totp")) {
        auth.cliResetTotp(name) catch |e| return dieErr("reset-totp failed", e);
        auditCli("cli.reset-totp", name);
        say("authenticator cleared; sign-in no longer requires a code unless the account requires enrollment; sessions dropped\n");
    } else if (std.mem.eql(u8, cmd, "delete")) {
        auth.cliDelete(name) catch |e| return dieErr("delete failed", e);
        var pb: [256]u8 = undefined;
        const p = try std.fmt.bufPrintZ(&pb, "{s}/secrets/{s}", .{ cfg.root, initial });
        _ = c.unlink(p);
        auditCli("cli.delete", name);
        say("deleted\n");
    } else if (std.mem.eql(u8, cmd, "totp-code")) {
        if (!is_test) return die("totp-code is only for test_ accounts");
        const code = auth.cliTotpCode(name) catch |e| return dieErr("totp-code failed", e);
        var ob: [16]u8 = undefined;
        say(try std.fmt.bufPrint(&ob, "{d:0>6}\n", .{code}));
    } else return die("unknown command");
}

fn say(s: []const u8) void {
    _ = c.write(1, s.ptr, s.len);
}
fn die(s: []const u8) void {
    _ = c.write(2, s.ptr, s.len);
    _ = c.write(2, "\n", 1);
    c._exit(2);
}
fn dieErr(s: []const u8, e: anyerror) void {
    var b: [128]u8 = undefined;
    die(std.fmt.bufPrint(&b, "{s}: {s}", .{ s, @errorName(e) }) catch s);
}
fn auditCli(action: []const u8, target: []const u8) void {
    audit("cli", "local", action, target, "ok");
}

/// Append-only audit log (JSON lines). The file has chattr +a set at install.
pub fn audit(user: []const u8, ip: []const u8, action: []const u8, detail: []const u8, result: []const u8) void {
    var arena = std.heap.ArenaAllocator.init(std.heap.c_allocator);
    defer arena.deinit();
    const a = arena.allocator();
    var l: std.ArrayList(u8) = .empty;
    var tb: [32]u8 = undefined;
    l.print(a, "{{\"ts\":\"{s}\",\"user\":", .{util.isoTime(&tb, util.now())}) catch return;
    util.jsonStrLossy(&l, a, user) catch return;
    l.appendSlice(a, ",\"ip\":") catch return;
    util.jsonStrLossy(&l, a, ip) catch return;
    l.appendSlice(a, ",\"action\":") catch return;
    util.jsonStrLossy(&l, a, action) catch return;
    l.appendSlice(a, ",\"detail\":") catch return;
    util.jsonStrLossy(&l, a, detail[0..@min(detail.len, 300)]) catch return;
    l.appendSlice(a, ",\"result\":") catch return;
    util.jsonStrLossy(&l, a, result[0..@min(result.len, 200)]) catch return;
    l.appendSlice(a, "}\n") catch return;
    util.appendLine(cfg.audit, l.items) catch {};
}

fn serve() !void {
    auth.load();
    const fd = c.socket(c.AF.INET, c.SOCK.STREAM | c.SOCK.CLOEXEC, 0);
    if (fd < 0) return error.SocketFailed;
    var one: c_int = 1;
    _ = c.setsockopt(fd, c.SOL.SOCKET, c.SO.REUSEADDR, &one, @sizeOf(c_int));
    var addr: c.sockaddr.in = .{ .port = std.mem.nativeToBig(u16, cfg.port), .addr = std.mem.nativeToBig(u32, 0x7f000001) };
    if (c.bind(fd, @ptrCast(&addr), @sizeOf(c.sockaddr.in)) != 0) return error.BindFailed;
    if (c.listen(fd, 128) != 0) return error.ListenFailed;
    std.log.info("coven listening on 127.0.0.1:{d} (root {s})", .{ cfg.port, cfg.root });
    audit("system", "local", "serve.start", "", "ok");
    while (true) {
        const cfd = c.accept(fd, null, null);
        if (cfd < 0) continue;
        if (active_conns.load(.monotonic) >= 96) {
            http.writeAll(cfd, "HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");
            _ = c.close(cfd);
            continue;
        }
        _ = active_conns.fetchAdd(1, .monotonic);
        const t = std.Thread.spawn(.{ .stack_size = 1024 * 1024 }, handleConn, .{cfd}) catch {
            _ = active_conns.fetchSub(1, .monotonic);
            _ = c.close(cfd);
            continue;
        };
        t.detach();
    }
}

fn handleConn(fd: c.fd_t) void {
    defer _ = active_conns.fetchSub(1, .monotonic);
    defer _ = c.close(fd);
    var arena = std.heap.ArenaAllocator.init(std.heap.c_allocator);
    defer arena.deinit();
    const a = arena.allocator();
    const req_opt = http.readRequest(a, fd, 1024 * 1024, true) catch |e| {
        const code: u16 = if (e == error.BodyTooLarge) 413 else 400;
        sendResp(a, fd, .{ .status = code, .body = "{\"error\":\"bad request\"}" }, "GET");
        return;
    };
    const req = req_opt orelse return;
    const resp = route(a, &req) catch |e| blk: {
        std.log.err("{s} {s}: {s}", .{ req.method, req.path, @errorName(e) });
        break :blk Resp{ .status = 500, .body = "{\"error\":\"internal error\"}" };
    };
    sendResp(a, fd, resp, req.method);
}

const CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; font-src 'self'; frame-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'";

fn sendResp(a: Allocator, fd: c.fd_t, r: Resp, method: []const u8) void {
    const sec = if (r.raw_upstream) "" else "Content-Security-Policy: " ++ CSP ++ "\r\nX-Frame-Options: DENY\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nCross-Origin-Opener-Policy: same-origin\r\n";
    const cache = if (r.raw_upstream) "" else if (std.mem.startsWith(u8, r.ctype, "application/json") or std.mem.startsWith(u8, r.ctype, "text/html")) "Cache-Control: no-store\r\n" else "Cache-Control: private, max-age=300\r\n";
    const head = std.fmt.allocPrint(a, "HTTP/1.1 {d} {s}\r\nContent-Type: {s}\r\nContent-Length: {d}\r\nConnection: close\r\n{s}{s}{s}\r\n", .{ r.status, http.statusText(r.status), r.ctype, r.body.len, sec, cache, r.headers }) catch return;
    http.writeAll(fd, head);
    if (!std.mem.eql(u8, method, "HEAD")) http.writeAll(fd, r.body);
}

pub fn clientIp(req: *const http.Request) []const u8 {
    // Bound to 127.0.0.1, so every peer is loopback (Caddy via tunnel, or local tests):
    // X-Real-IP (set by Caddy from the TCP peer) is trusted only because the peer is loopback.
    if (req.peer_loopback) {
        if (req.header("X-Real-IP")) |ip| if (ip.len > 0 and ip.len <= 64) return ip;
    }
    return "127.0.0.1";
}

pub fn originOk(req: *const http.Request) bool {
    const origin = req.header("Origin") orelse return false;
    for (TRUSTED_ORIGINS) |o| if (std.mem.eql(u8, origin, o)) return true;
    return false;
}

pub fn jsonErr(a: Allocator, status: u16, msg: []const u8) !Resp {
    var l: std.ArrayList(u8) = .empty;
    try l.appendSlice(a, "{\"error\":");
    try util.jsonStr(&l, a, msg);
    try l.append(a, '}');
    return .{ .status = status, .body = l.items };
}

fn route(a: Allocator, req: *const http.Request) !Resp {
    const p = req.path;
    if (std.mem.indexOf(u8, p, "..") != null) return jsonErr(a, 400, "bad path");
    if (std.mem.eql(u8, p, "/coven")) return .{ .status = 308, .headers = "Location: /coven/\r\n", .ctype = "text/plain" };
    // /health: used by the old VPS tunnel watchdog (start_one 18090 8070); Caddy only forwards /coven*.
    if (std.mem.eql(u8, p, "/coven/healthz") or std.mem.eql(u8, p, "/health")) return .{ .body = "{\"status\":\"ok\"}" };
    if (std.mem.eql(u8, p, "/coven/") or std.mem.eql(u8, p, "/coven/index.html")) return static(a, "index.html");
    if (std.mem.startsWith(u8, p, "/coven/static/")) return static(a, p["/coven/static/".len..]);
    if (std.mem.startsWith(u8, p, "/coven/api/")) return api(a, req, p["/coven/api/".len..]);
    if (std.mem.eql(u8, p, "/coven/grafana") or std.mem.startsWith(u8, p, "/coven/grafana/")) return proxy(a, req, 3000, "grafana");
    if (std.mem.eql(u8, p, "/coven/prometheus") or std.mem.startsWith(u8, p, "/coven/prometheus/")) return proxy(a, req, 9090, "prometheus");
    return jsonErr(a, 404, "not found");
}

fn static(a: Allocator, name: []const u8) !Resp {
    if (!util.validName(name, 64)) return jsonErr(a, 404, "not found");
    const path = try std.fmt.allocPrint(a, "{s}/{s}", .{ cfg.www, name });
    const data = util.readFileAlloc(a, path, 4 * 1024 * 1024) catch return jsonErr(a, 404, "not found");
    const ct: []const u8 = if (std.mem.endsWith(u8, name, ".html")) "text/html; charset=utf-8" else if (std.mem.endsWith(u8, name, ".js")) "text/javascript; charset=utf-8" else if (std.mem.endsWith(u8, name, ".css")) "text/css; charset=utf-8" else if (std.mem.endsWith(u8, name, ".svg")) "image/svg+xml" else if (std.mem.endsWith(u8, name, ".png")) "image/png" else if (std.mem.endsWith(u8, name, ".ico")) "image/x-icon" else "application/octet-stream";
    return .{ .ctype = ct, .body = data };
}

// ------------------------------------------------------------------ auth API
const LoginBody = struct { username: []const u8 = "", password: []const u8 = "", code: []const u8 = "" };
const PwBody = struct { current: []const u8 = "", new: []const u8 = "" };
const CodeBody = struct { code: []const u8 = "" };
const DisableBody = struct { password: []const u8 = "", code: []const u8 = "" };

fn cookieHeader(a: Allocator, tok: ?[]const u8) ![]const u8 {
    if (tok) |t| return std.fmt.allocPrint(a, "Set-Cookie: {s}={s}; Path=/coven; HttpOnly; Secure; SameSite=Strict; Max-Age={d}\r\n", .{ auth.COOKIE, t, auth.ABS_TTL });
    return std.fmt.allocPrint(a, "Set-Cookie: {s}=; Path=/coven; HttpOnly; Secure; SameSite=Strict; Max-Age=0\r\n", .{auth.COOKIE});
}

/// Fresh site-wide SSO cookie for a user who just reached (or still has) a FULL sign-in. Empty on failure
/// (the console keeps working; the rest of the site just stays signed out).
fn ssoCookie(a: Allocator, name: []const u8) []const u8 {
    if (auth.ssoUser(name) == null) return "";
    var tb: [sso.MAX_TOKEN]u8 = undefined;
    const t = sso.mint(name, &tb) catch |e| {
        std.log.err("sso mint failed: {s}", .{@errorName(e)});
        return "";
    };
    return sso.setCookie(a, t) catch "";
}

fn introspect(a: Allocator, ck: ?[]const u8) !Resp {
    const no = Resp{ .status = 401, .body = "{\"active\":false}" };
    const h = ck orelse return no;
    const tok = auth.cookieValue(h, sso.COOKIE) orelse return no;
    const cl = sso.verify(tok) orelse return no;
    const name = cl.user[0..cl.user_len];
    const u = auth.ssoUser(name) orelse return no;
    var l: std.ArrayList(u8) = .empty;
    try l.print(a, "{{\"active\":true,\"user\":\"{s}\",\"role\":\"{s}\",\"display\":", .{ name, @tagName(u.role) });
    try util.jsonStr(&l, a, u.display[0..u.display_len]);
    try l.print(a, ",\"epoch\":{d},\"iat\":{d},\"exp\":{d}}}", .{ cl.epoch, cl.iat, cl.exp });
    return .{ .body = l.items };
}

fn stageName(s: auth.Stage) []const u8 {
    return switch (s) {
        .change_password => "change_password",
        .enroll_totp => "enroll_totp",
        .full => "full",
    };
}

pub fn parseBody(comptime T: type, a: Allocator, body: []const u8) ?T {
    if (body.len == 0) return T{};
    return std.json.parseFromSliceLeaky(T, a, body, .{ .ignore_unknown_fields = true }) catch null;
}

fn api(a: Allocator, req: *const http.Request, sub: []const u8) !Resp {
    const is_post = std.mem.eql(u8, req.method, "POST");
    const is_get = std.mem.eql(u8, req.method, "GET") or std.mem.eql(u8, req.method, "HEAD");
    if (!is_post and !is_get) return jsonErr(a, 405, "method not allowed");
    const ip = clientIp(req);
    const ck = req.header("Cookie");
    // Site SSO introspection (GET, no console session needed; answers only for the presented cookie).
    // Community app on the old VPS: http://127.0.0.1:18090/coven/api/sso/introspect via the existing tunnel.
    if (std.mem.eql(u8, sub, "sso/introspect")) {
        if (!is_get) return jsonErr(a, 405, "GET only");
        return introspect(a, ck);
    }
    // Every POST: Origin must be a trusted origin (CSRF layer 1; SameSite=Strict is layer 2).
    if (is_post and !originOk(req)) {
        audit("-", ip, "csrf.origin_rejected", sub, "403");
        return jsonErr(a, 403, "origin not allowed");
    }

    if (std.mem.eql(u8, sub, "login")) {
        if (!is_post) return jsonErr(a, 405, "POST only");
        const b = parseBody(LoginBody, a, req.body) orelse return jsonErr(a, 400, "invalid json");
        const r = auth.login(b.username, b.password, b.code, ip);
        audit(b.username[0..@min(b.username.len, 40)], ip, "login", "", if (r.status == 200) stageName(r.stage.?) else r.msg);
        if (r.status == 429) {
            const hdr = try std.fmt.allocPrint(a, "Retry-After: {d}\r\n", .{r.retry_after});
            var e = try jsonErr(a, 429, r.msg);
            e.headers = hdr;
            return e;
        }
        if (r.status != 200) return jsonErr(a, r.status, r.msg);
        const body = try std.fmt.allocPrint(a, "{{\"status\":\"ok\",\"stage\":\"{s}\"}}", .{stageName(r.stage.?)});
        const site = if (r.stage.? == .full) ssoCookie(a, b.username) else "";
        return .{ .body = body, .headers = try std.fmt.allocPrint(a, "{s}{s}", .{ try cookieHeader(a, &r.token), site }) };
    }
    if (std.mem.eql(u8, sub, "logout")) {
        const s = auth.session(ck);
        if (s) |sv| if (!csrfOk(req, &sv)) return jsonErr(a, 403, "csrf token missing or wrong");
        auth.logout(ck);
        if (s == null) {
            // console session already gone: still end the site login that this browser holds
            if (ck) |h| if (auth.cookieValue(h, sso.COOKIE)) |t| if (sso.verify(t)) |cl| sso.bump(cl.user[0..cl.user_len]);
        }
        audit(if (s) |sv| sv.user[0..sv.user_len] else "-", ip, "logout", "", "ok");
        return .{ .body = "{\"status\":\"ok\"}", .headers = try std.fmt.allocPrint(a, "{s}{s}", .{ try cookieHeader(a, null), try sso.setCookie(a, null) }) };
    }

    const sv = auth.session(ck) orelse return jsonErr(a, 401, "sign in required");
    const user = sv.user[0..sv.user_len];
    if (is_post and !csrfOk(req, &sv)) {
        audit(user, ip, "csrf.token_rejected", sub, "403");
        return jsonErr(a, 403, "csrf token missing or wrong");
    }

    if (std.mem.eql(u8, sub, "me")) {
        var l: std.ArrayList(u8) = .empty;
        try l.print(a, "{{\"user\":\"{s}\",\"stage\":\"{s}\",\"csrf\":\"{s}\",\"idle_timeout_s\":{d},\"has_totp\":{},\"totp_optional\":{},\"role\":\"{s}\",\"display\":", .{ user, stageName(sv.stage), sv.csrf, sv.expires_in, sv.has_totp, sv.totp_optional, @tagName(sv.role) });
        try util.jsonStr(&l, a, sv.display[0..sv.display_len]);
        try l.append(a, '}');
        return .{ .body = l.items };
    }
    if (std.mem.eql(u8, sub, "password")) {
        if (!is_post) return jsonErr(a, 405, "POST only");
        const b = parseBody(PwBody, a, req.body) orelse return jsonErr(a, 400, "invalid json");
        const r = auth.changePassword(ck, b.current, b.new);
        audit(user, ip, "password.change", "", r.msg);
        if (r.status != 200) return jsonErr(a, r.status, r.msg);
        // epoch was bumped (old site tokens dead); a full session gets a fresh one, otherwise clear it
        const site = if (r.stage.? == .full) ssoCookie(a, user) else try sso.setCookie(a, null);
        return .{ .body = try std.fmt.allocPrint(a, "{{\"status\":\"ok\",\"stage\":\"{s}\"}}", .{stageName(r.stage.?)}), .headers = site };
    }
    if (std.mem.eql(u8, sub, "totp/setup")) {
        const r = auth.totpSetup(ck);
        if (r.status != 200) return jsonErr(a, r.status, "authenticator enrollment is not open for this session");
        const sec = r.secret_b32[0..r.secret_len];
        const u = r.user[0..r.user_len];
        audit(user, ip, "totp.setup_shown", "", "ok");
        return .{ .body = try std.fmt.allocPrint(a, "{{\"secret\":\"{s}\",\"uri\":\"otpauth://totp/Coven%20fizz.beer:{s}?secret={s}&issuer=Coven%20fizz.beer&algorithm=SHA1&digits=6&period=30\"}}", .{ sec, u, sec }) };
    }
    if (std.mem.eql(u8, sub, "totp/confirm")) {
        if (!is_post) return jsonErr(a, 405, "POST only");
        const b = parseBody(CodeBody, a, req.body) orelse return jsonErr(a, 400, "invalid json");
        const r = auth.totpConfirm(ck, b.code);
        audit(user, ip, "totp.enroll", "", if (r.status == 200) "totp enrolled" else r.msg);
        if (r.status != 200) return jsonErr(a, r.status, r.msg);
        return .{ .body = "{\"status\":\"ok\",\"stage\":\"full\"}", .headers = ssoCookie(a, user) };
    }
    if (std.mem.eql(u8, sub, "totp/skip")) {
        if (!is_post) return jsonErr(a, 405, "POST only");
        const r = auth.totpSkip(ck);
        audit(user, ip, "totp.skip", "", if (r.status == 200) "totp skipped" else r.msg);
        if (r.status != 200) return jsonErr(a, r.status, r.msg);
        return .{ .body = "{\"status\":\"ok\",\"stage\":\"full\"}", .headers = ssoCookie(a, user) };
    }

    // Everything below needs a fully authenticated session (password changed; authenticator only if enrolled).
    if (sv.stage != .full) return jsonErr(a, 403, "finish sign-in first (password change / authenticator)");
    if (std.mem.eql(u8, sub, "totp/disable")) {
        if (!is_post) return jsonErr(a, 405, "POST only");
        const b = parseBody(DisableBody, a, req.body) orelse return jsonErr(a, 400, "invalid json");
        const r = auth.totpDisable(ck, b.password, b.code);
        audit(user, ip, "totp.disable", "", if (r.status == 200) "totp disabled" else r.msg);
        if (r.status != 200) return jsonErr(a, r.status, r.msg);
        return .{ .body = "{\"status\":\"ok\",\"has_totp\":false}", .headers = ssoCookie(a, user) };
    }
    if (std.mem.eql(u8, sub, "sso/refresh")) {
        // Sliding refresh from a live, full console session (app.js calls this after sign-in checks).
        if (!is_post) return jsonErr(a, 405, "POST only");
        const site = ssoCookie(a, user);
        if (site.len == 0) return jsonErr(a, 503, "site sign-in unavailable");
        return .{ .body = try std.fmt.allocPrint(a, "{{\"status\":\"ok\",\"ttl_s\":{d}}}", .{sso.TTL}), .headers = site };
    }
    // Role gate (server side, deny by default): members reach only their own services. The role is re-read
    // from users.db on every request (auth.session), so demoting/disabling takes effect immediately.
    if (sv.role == .member and !memberAllowed(sub, is_post)) {
        audit(user, ip, "member.forbidden", sub, "403");
        return jsonErr(a, 403, "members cannot use this; admins only");
    }
    if (std.mem.startsWith(u8, sub, "members")) {
        const r = try members(a, req, sub, user, ip, is_post);
        return r;
    }
    const ctx = panels.Ctx{ .a = a, .req = req, .user = user, .ip = ip, .is_post = is_post, .role = sv.role };
    const r = try panels.dispatch(&ctx, sub);
    if (is_post) {
        const short = if (r.body.len > 160) r.body[0..160] else r.body;
        audit(user, ip, sub, panels.auditDetail(a, req.body), if (r.status == 200) "ok" else short);
    }
    return r;
}

fn csrfOk(req: *const http.Request, sv: *const auth.SessionView) bool {
    const got = req.header("X-Coven-CSRF") orelse return false;
    return util.ctEq(got, &sv.csrf);
}

// ------------------------------------------------------------------ members
/// Member allowlist (everything else is admin-only). The bot backend applies its own per-role rules on top
/// (no medical research mode, no infra tools for members) and scopes all data by user id.
pub fn memberAllowed(sub: []const u8, is_post: bool) bool {
    const eq = std.mem.eql;
    if (!is_post and (eq(u8, sub, "home") or eq(u8, sub, "paper") or eq(u8, sub, "paper/file"))) return true;
    if (std.mem.startsWith(u8, sub, "bot/")) {
        const rest = sub["bot/".len..];
        // admin maintenance route of the bot backend is never reachable by members
        if (std.mem.startsWith(u8, rest, "admin")) return false;
        return true;
    }
    return false;
}

const MemberBody = struct {
    user: []const u8 = "",
    display: ?[]const u8 = null,
    enabled: ?bool = null,
    require_totp: ?bool = null,
    confirm: bool = false,
    purge_bot_data: bool = true,
};

fn memberPwResp(a: Allocator, r: auth.MemberOut, name: []const u8) !Resp {
    // The one and only time this password exists outside the argon2 hash: this response body
    // (Cache-Control: no-store). Never logged or audited.
    var l: std.ArrayList(u8) = .empty;
    try l.print(a, "{{\"status\":\"ok\",\"user\":\"{s}\",\"initial_password\":\"{s}\",\"note\":\"shown once; not stored anywhere in plaintext. The member must change it at first sign-in.\"}}", .{ name, r.pw[0..] });
    return .{ .body = l.items };
}

fn members(a: Allocator, req: *const http.Request, sub: []const u8, admin: []const u8, ip: []const u8, is_post: bool) !Resp {
    const eq = std.mem.eql;
    if (eq(u8, sub, "members")) {
        if (is_post) return jsonErr(a, 405, "GET only");
        return .{ .body = try auth.accountsJson(a) };
    }
    if (!is_post) return jsonErr(a, 405, "POST only");
    const b = parseBody(MemberBody, a, req.body) orelse return jsonErr(a, 400, "invalid json");
    const name = b.user;
    if (!util.validName(name, 31)) return jsonErr(a, 400, "bad username");
    if (eq(u8, sub, "members/add")) {
        const r = auth.memberCreate(name, b.display orelse "", b.require_totp orelse false);
        audit(admin, ip, "member.add", name, if (r.status == 200) (if (b.require_totp orelse false) "ok totp=required" else "ok totp=optional") else r.msg);
        if (r.status != 200) return jsonErr(a, r.status, r.msg);
        return memberPwResp(a, r, name);
    }
    if (eq(u8, sub, "members/update")) {
        const r = auth.memberUpdate(name, b.display, b.enabled, b.require_totp);
        const det = try std.fmt.allocPrint(a, "{s} display={s} enabled={s} require_totp={s}", .{ name, if (b.display != null) "set" else "-", if (b.enabled) |e| (if (e) "yes" else "no") else "-", if (b.require_totp) |t| (if (t) "yes" else "no") else "-" });
        audit(admin, ip, "member.update", det, if (r.status == 200) "ok" else r.msg);
        if (r.status != 200) return jsonErr(a, r.status, r.msg);
        return .{ .body = "{\"status\":\"ok\"}" };
    }
    if (eq(u8, sub, "members/reset-password")) {
        if (!b.confirm) return jsonErr(a, 428, "confirm required");
        const r = auth.memberResetPassword(name);
        audit(admin, ip, "member.reset_password", name, if (r.status == 200) "ok (shown once to the admin)" else r.msg);
        if (r.status != 200) return jsonErr(a, r.status, r.msg);
        return memberPwResp(a, r, name);
    }
    if (eq(u8, sub, "members/reset-totp")) {
        if (!b.confirm) return jsonErr(a, 428, "confirm required");
        const r = auth.memberResetTotp(name);
        audit(admin, ip, "member.reset_totp", name, if (r.status == 200) "ok" else r.msg);
        if (r.status != 200) return jsonErr(a, r.status, r.msg);
        return .{ .body = "{\"status\":\"ok\"}" };
    }
    if (eq(u8, sub, "members/delete")) {
        if (!b.confirm) return jsonErr(a, 428, "confirm required");
        const r = auth.memberDelete(name);
        if (r.status != 200) {
            audit(admin, ip, "member.delete", name, r.msg);
            return jsonErr(a, r.status, r.msg);
        }
        const purge = try panels.botPurge(a, admin, name);
        audit(admin, ip, "member.delete", name, purge);
        var l: std.ArrayList(u8) = .empty;
        try l.print(a, "{{\"status\":\"deleted\",\"user\":\"{s}\",\"bot_data\":", .{name});
        try util.jsonStrLossy(&l, a, purge);
        try l.append(a, '}');
        return .{ .body = l.items };
    }
    return jsonErr(a, 404, "unknown members api");
}

// ------------------------------------------------------------------ auth proxy (Grafana / Prometheus)
fn proxy(a: Allocator, req: *const http.Request, port: u16, name: []const u8) !Resp {
    const ip = clientIp(req);
    const sv = auth.session(req.header("Cookie"));
    if (sv == null or sv.?.stage != .full) {
        if (std.mem.eql(u8, req.method, "GET")) return .{ .status = 302, .ctype = "text/plain", .headers = "Location: /coven/\r\n" };
        return jsonErr(a, 401, "sign in required");
    }
    const user = sv.?.user[0..sv.?.user_len];
    if (sv.?.role != .admin) {
        audit(user, ip, "member.forbidden", name, "403");
        return jsonErr(a, 403, "members cannot use this; admins only");
    }
    const mutating = !(std.mem.eql(u8, req.method, "GET") or std.mem.eql(u8, req.method, "HEAD"));
    if (mutating and !originOk(req)) {
        audit(user, ip, "csrf.origin_rejected", name, "403");
        return jsonErr(a, 403, "origin not allowed");
    }
    const allowed_methods = [_][]const u8{ "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE" };
    var mok = false;
    for (allowed_methods) |m| if (std.mem.eql(u8, req.method, m)) {
        mok = true;
    };
    if (!mok) return jsonErr(a, 405, "method not allowed");
    // Forward a small allowlist of request headers; never forward client X-WEBAUTH-USER.
    var hdrs: std.ArrayList(u8) = .empty;
    const fwd = [_][]const u8{ "Accept", "Accept-Language", "Content-Type", "X-Grafana-Org-Id", "X-Grafana-Device-Id", "X-Grafana-Action", "X-Requested-With", "X-Dashboard-Uid", "X-Datasource-Uid", "X-Panel-Id", "X-Plugin-Id", "X-Query-Group-Id", "If-None-Match", "If-Modified-Since", "Origin", "Referer" };
    for (fwd) |h| if (req.header(h)) |v| {
        if (std.mem.indexOfAny(u8, v, "\r\n") != null) continue;
        try hdrs.print(a, "{s}: {s}\r\n", .{ h, v });
    };
    if (req.header("Cookie")) |ck| {
        // pass Grafana's own cookies, drop the coven session cookie
        var it = std.mem.splitScalar(u8, ck, ';');
        var first = true;
        var cl: std.ArrayList(u8) = .empty;
        while (it.next()) |part| {
            const pt = std.mem.trim(u8, part, " ");
            if (pt.len == 0 or std.mem.startsWith(u8, pt, auth.COOKIE ++ "=")) continue;
            if (!first) try cl.appendSlice(a, "; ");
            try cl.appendSlice(a, pt);
            first = false;
        }
        if (cl.items.len > 0 and std.mem.indexOfAny(u8, cl.items, "\r\n") == null) try hdrs.print(a, "Cookie: {s}\r\n", .{cl.items});
    }
    if (port == 3000) try hdrs.print(a, "X-WEBAUTH-USER: {s}\r\n", .{user});
    const host = req.header("Host") orelse "127.0.0.1";
    if (std.mem.indexOfAny(u8, host, "\r\n") != null) return jsonErr(a, 400, "bad host");
    try hdrs.print(a, "X-Forwarded-Host: {s}\r\nX-Forwarded-Proto: https\r\n", .{host});
    const up = http.fetchHost(a, port, req.method, req.target, host, hdrs.items, req.body, 60, 64 * 1024 * 1024) catch {
        return jsonErr(a, 502, "upstream unavailable");
    };
    if (mutating) audit(user, ip, try std.fmt.allocPrint(a, "{s}.{s}", .{ name, req.method }), req.path, try std.fmt.allocPrint(a, "{d}", .{up.status}));
    // Relay upstream headers except hop-by-hop/length.
    var out_h: std.ArrayList(u8) = .empty;
    var ctype: []const u8 = "application/octet-stream";
    var it = std.mem.splitSequence(u8, up.headers, "\r\n");
    while (it.next()) |line| {
        const colon = std.mem.indexOfScalar(u8, line, ':') orelse continue;
        const hn = std.mem.trim(u8, line[0..colon], " ");
        const skip = [_][]const u8{ "Connection", "Content-Length", "Transfer-Encoding", "Keep-Alive", "Content-Type" };
        var s = false;
        for (skip) |k| if (std.ascii.eqlIgnoreCase(hn, k)) {
            s = true;
        };
        if (std.ascii.eqlIgnoreCase(hn, "Content-Type")) ctype = std.mem.trim(u8, line[colon + 1 ..], " ");
        if (s) continue;
        try out_h.appendSlice(a, line);
        try out_h.appendSlice(a, "\r\n");
    }
    return .{ .status = up.status, .ctype = ctype, .body = up.body, .headers = out_h.items, .raw_upstream = true };
}
