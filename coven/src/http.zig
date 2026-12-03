//! http.zig — minimal HTTP/1.1 server-side parsing + loopback HTTP/1.0 client (libc sockets).
const std = @import("std");
const c = std.c;
const Allocator = std.mem.Allocator;

pub const MAX_HEADER = 32 * 1024;

pub const Request = struct {
    method: []const u8,
    target: []const u8, // path?query
    path: []const u8,
    query: []const u8,
    headers_raw: []const u8, // header block (after request line), CRLF separated
    body: []const u8,
    peer_loopback: bool,

    pub fn header(self: *const Request, name: []const u8) ?[]const u8 {
        var it = std.mem.splitSequence(u8, self.headers_raw, "\r\n");
        while (it.next()) |line| {
            const colon = std.mem.indexOfScalar(u8, line, ':') orelse continue;
            if (std.ascii.eqlIgnoreCase(std.mem.trim(u8, line[0..colon], " "), name))
                return std.mem.trim(u8, line[colon + 1 ..], " \t");
        }
        return null;
    }

    pub fn queryParam(self: *const Request, name: []const u8) ?[]const u8 {
        var it = std.mem.splitScalar(u8, self.query, '&');
        while (it.next()) |kv| {
            const eq = std.mem.indexOfScalar(u8, kv, '=') orelse continue;
            if (std.mem.eql(u8, kv[0..eq], name)) return kv[eq + 1 ..];
        }
        return null;
    }
};

fn setTimeout(fd: c.fd_t, secs: i64) void {
    var tv: c.timeval = .{ .sec = @intCast(secs), .usec = 0 };
    _ = c.setsockopt(fd, c.SOL.SOCKET, c.SO.RCVTIMEO, &tv, @sizeOf(c.timeval));
    _ = c.setsockopt(fd, c.SOL.SOCKET, c.SO.SNDTIMEO, &tv, @sizeOf(c.timeval));
}

/// Reads one request (headers + Content-Length body). Returns null on EOF/garbage.
pub fn readRequest(a: Allocator, fd: c.fd_t, max_body: usize, peer_loopback: bool) !?Request {
    setTimeout(fd, 30);
    var buf: std.ArrayList(u8) = .empty;
    var tmp: [16384]u8 = undefined;
    var hdr_end: usize = 0;
    while (true) {
        const n = c.read(fd, &tmp, tmp.len);
        if (n <= 0) return null;
        try buf.appendSlice(a, tmp[0..@intCast(n)]);
        if (std.mem.indexOf(u8, buf.items, "\r\n\r\n")) |i| {
            hdr_end = i;
            break;
        }
        if (buf.items.len > MAX_HEADER) return error.HeaderTooLarge;
    }
    const head = buf.items[0..hdr_end];
    const line_end = std.mem.indexOf(u8, head, "\r\n") orelse head.len;
    const rl = head[0..line_end];
    var parts = std.mem.splitScalar(u8, rl, ' ');
    const method = parts.next() orelse return null;
    const target = parts.next() orelse return null;
    const proto = parts.next() orelse return null;
    if (!std.mem.startsWith(u8, proto, "HTTP/1.")) return null;
    if (target.len == 0 or target[0] != '/') return null;
    const qpos = std.mem.indexOfScalar(u8, target, '?');
    var req = Request{
        .method = method,
        .target = target,
        .path = if (qpos) |q| target[0..q] else target,
        .query = if (qpos) |q| target[q + 1 ..] else "",
        .headers_raw = if (line_end + 2 <= head.len) head[line_end + 2 ..] else "",
        .body = "",
        .peer_loopback = peer_loopback,
    };
    if (req.header("Transfer-Encoding") != null) return error.ChunkedUnsupported;
    var clen: usize = 0;
    if (req.header("Content-Length")) |cl| clen = std.fmt.parseInt(usize, cl, 10) catch return error.BadLength;
    if (clen > max_body) return error.BodyTooLarge;
    const body_start = hdr_end + 4;
    while (buf.items.len - body_start < clen) {
        const n = c.read(fd, &tmp, tmp.len);
        if (n <= 0) return null;
        try buf.appendSlice(a, tmp[0..@intCast(n)]);
    }
    // Re-slice from the (possibly reallocated) buffer.
    const all = buf.items;
    const h2 = all[0..hdr_end];
    const le2 = std.mem.indexOf(u8, h2, "\r\n") orelse h2.len;
    var p2 = std.mem.splitScalar(u8, h2[0..le2], ' ');
    req.method = p2.next().?;
    req.target = p2.next().?;
    const q2 = std.mem.indexOfScalar(u8, req.target, '?');
    req.path = if (q2) |q| req.target[0..q] else req.target;
    req.query = if (q2) |q| req.target[q + 1 ..] else "";
    req.headers_raw = if (le2 + 2 <= h2.len) h2[le2 + 2 ..] else "";
    req.body = all[body_start .. body_start + clen];
    return req;
}

pub fn writeAll(fd: c.fd_t, data: []const u8) void {
    var off: usize = 0;
    while (off < data.len) {
        const n = c.send(fd, data.ptr + off, data.len - off, c.MSG.NOSIGNAL);
        if (n <= 0) return;
        off += @intCast(n);
    }
}

pub fn statusText(code: u16) []const u8 {
    return switch (code) {
        200 => "OK",
        201 => "Created",
        204 => "No Content",
        301 => "Moved Permanently",
        302 => "Found",
        303 => "See Other",
        304 => "Not Modified",
        308 => "Permanent Redirect",
        400 => "Bad Request",
        401 => "Unauthorized",
        403 => "Forbidden",
        404 => "Not Found",
        405 => "Method Not Allowed",
        409 => "Conflict",
        413 => "Payload Too Large",
        429 => "Too Many Requests",
        500 => "Internal Server Error",
        502 => "Bad Gateway",
        503 => "Service Unavailable",
        504 => "Gateway Timeout",
        else => "Status",
    };
}

pub const Upstream = struct {
    status: u16,
    headers: []const u8, // raw header block without status line
    body: []const u8,
};

/// Loopback HTTP/1.0 client (so upstreams reply without chunked encoding).
pub fn fetch(a: Allocator, port: u16, method: []const u8, target: []const u8, extra_headers: []const u8, body: []const u8, timeout_s: i64, max: usize) !Upstream {
    var hb: [32]u8 = undefined;
    const host = try std.fmt.bufPrint(&hb, "127.0.0.1:{d}", .{port});
    return fetchHost(a, port, method, target, host, extra_headers, body, timeout_s, max);
}

pub fn fetchHost(a: Allocator, port: u16, method: []const u8, target: []const u8, host: []const u8, extra_headers: []const u8, body: []const u8, timeout_s: i64, max: usize) !Upstream {
    const fd = c.socket(c.AF.INET, c.SOCK.STREAM | c.SOCK.CLOEXEC, 0);
    if (fd < 0) return error.SocketFailed;
    defer _ = c.close(fd);
    setTimeout(fd, timeout_s);
    var addr: c.sockaddr.in = .{ .port = std.mem.nativeToBig(u16, port), .addr = std.mem.nativeToBig(u32, 0x7f000001) };
    if (c.connect(fd, @ptrCast(&addr), @sizeOf(c.sockaddr.in)) != 0) return error.ConnectFailed;
    const req = try std.fmt.allocPrint(a, "{s} {s} HTTP/1.0\r\nHost: {s}\r\nConnection: close\r\n{s}Content-Length: {d}\r\n\r\n", .{ method, target, host, extra_headers, body.len });
    writeAll(fd, req);
    if (body.len > 0) writeAll(fd, body);
    var out: std.ArrayList(u8) = .empty;
    var tmp: [65536]u8 = undefined;
    while (true) {
        const n = c.read(fd, &tmp, tmp.len);
        if (n < 0) {
            if (out.items.len == 0) return error.Timeout;
            break;
        }
        if (n == 0) break;
        if (out.items.len + @as(usize, @intCast(n)) > max) return error.TooLarge;
        try out.appendSlice(a, tmp[0..@intCast(n)]);
    }
    const all = out.items;
    const he = std.mem.indexOf(u8, all, "\r\n\r\n") orelse return error.BadResponse;
    const sl_end = std.mem.indexOf(u8, all[0..he], "\r\n") orelse he;
    var sp = std.mem.splitScalar(u8, all[0..sl_end], ' ');
    _ = sp.next();
    const code = std.fmt.parseInt(u16, sp.next() orelse "502", 10) catch 502;
    return .{ .status = code, .headers = if (sl_end + 2 <= he) all[sl_end + 2 .. he] else "", .body = all[he + 4 ..] };
}

pub fn upstreamHeader(headers: []const u8, name: []const u8) ?[]const u8 {
    var it = std.mem.splitSequence(u8, headers, "\r\n");
    while (it.next()) |line| {
        const colon = std.mem.indexOfScalar(u8, line, ':') orelse continue;
        if (std.ascii.eqlIgnoreCase(std.mem.trim(u8, line[0..colon], " "), name)) return std.mem.trim(u8, line[colon + 1 ..], " \t");
    }
    return null;
}
