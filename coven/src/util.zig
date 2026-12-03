//! util.zig — small libc-backed helpers (Zig 0.16): time, randomness, files, JSON escaping.
const std = @import("std");
const c = std.c;
const Allocator = std.mem.Allocator;

extern "c" fn getrandom(buf: [*]u8, len: usize, flags: c_uint) isize;
extern "c" fn time(t: ?*i64) i64;

pub fn now() i64 {
    return time(null);
}

pub fn randomBytes(buf: []u8) void {
    var off: usize = 0;
    while (off < buf.len) {
        const n = getrandom(buf.ptr + off, buf.len - off, 0);
        if (n <= 0) @panic("getrandom failed");
        off += @intCast(n);
    }
}

pub fn hexEncode(src: []const u8, out: []u8) []const u8 {
    const digits = "0123456789abcdef";
    for (src, 0..) |b, i| {
        out[2 * i] = digits[b >> 4];
        out[2 * i + 1] = digits[b & 15];
    }
    return out[0 .. 2 * src.len];
}

pub fn ctEq(a: []const u8, b: []const u8) bool {
    if (a.len != b.len) return false;
    var d: u8 = 0;
    for (a, b) |x, y| d |= x ^ y;
    return d == 0;
}

fn toZ(buf: []u8, s: []const u8) ![*:0]const u8 {
    if (s.len + 1 > buf.len) return error.NameTooLong;
    @memcpy(buf[0..s.len], s);
    buf[s.len] = 0;
    return @ptrCast(buf.ptr);
}

pub fn readFileAlloc(a: Allocator, path: []const u8, max: usize) ![]u8 {
    var pb: [1024]u8 = undefined;
    const fd = c.open(try toZ(&pb, path), .{ .ACCMODE = .RDONLY, .CLOEXEC = true });
    if (fd < 0) return error.FileNotFound;
    defer _ = c.close(fd);
    var list: std.ArrayList(u8) = .empty;
    errdefer list.deinit(a);
    var buf: [16384]u8 = undefined;
    while (true) {
        const n = c.read(fd, &buf, buf.len);
        if (n < 0) return error.ReadFailed;
        if (n == 0) break;
        if (list.items.len + @as(usize, @intCast(n)) > max) return error.FileTooBig;
        try list.appendSlice(a, buf[0..@intCast(n)]);
    }
    return list.toOwnedSlice(a);
}

/// Read only the last `max` bytes of a file (for log tails).
pub fn readTailAlloc(a: Allocator, path: []const u8, max: usize) ![]u8 {
    const all = try readFileAlloc(a, path, 64 * 1024 * 1024);
    if (all.len <= max) return all;
    var start = all.len - max;
    while (start < all.len and all[start] != '\n') start += 1;
    return all[@min(start + 1, all.len)..];
}

pub fn fileExists(path: []const u8) bool {
    var pb: [1024]u8 = undefined;
    const z = toZ(&pb, path) catch return false;
    return c.access(z, 0) == 0;
}

/// Atomic write: tmp file (mode), fsync, rename.
pub fn writeFileAtomic(path: []const u8, data: []const u8, mode: c.mode_t) !void {
    var tb: [1024]u8 = undefined;
    var pb: [1024]u8 = undefined;
    const tmp = try std.fmt.bufPrint(&tb, "{s}.tmp", .{path});
    const tz = try toZ(&pb, tmp);
    const fd = c.open(tz, .{ .ACCMODE = .WRONLY, .CREAT = true, .TRUNC = true, .CLOEXEC = true }, mode);
    if (fd < 0) return error.OpenFailed;
    var off: usize = 0;
    while (off < data.len) {
        const n = c.write(fd, data.ptr + off, data.len - off);
        if (n <= 0) {
            _ = c.close(fd);
            return error.WriteFailed;
        }
        off += @intCast(n);
    }
    _ = c.fchmod(fd, mode);
    _ = c.fsync(fd);
    _ = c.close(fd);
    var pb2: [1024]u8 = undefined;
    if (c.rename(tz, try toZ(&pb2, path)) != 0) return error.RenameFailed;
}

/// Append a line (O_APPEND; works with chattr +a).
pub fn appendLine(path: []const u8, line: []const u8) !void {
    var pb: [1024]u8 = undefined;
    const fd = c.open(try toZ(&pb, path), .{ .ACCMODE = .WRONLY, .CREAT = true, .APPEND = true, .CLOEXEC = true }, @as(c.mode_t, 0o600));
    if (fd < 0) return error.OpenFailed;
    defer _ = c.close(fd);
    _ = c.write(fd, line.ptr, line.len);
}

pub fn jsonStr(list: *std.ArrayList(u8), a: Allocator, s: []const u8) !void {
    try list.append(a, '"');
    for (s) |ch| switch (ch) {
        '"' => try list.appendSlice(a, "\\\""),
        '\\' => try list.appendSlice(a, "\\\\"),
        '\n' => try list.appendSlice(a, "\\n"),
        '\r' => try list.appendSlice(a, "\\r"),
        '\t' => try list.appendSlice(a, "\\t"),
        0...8, 11, 12, 14...0x1f, 0x7f => try list.print(a, "\\u{x:0>4}", .{ch}),
        else => try list.append(a, ch),
    };
    try list.append(a, '"');
}

/// Escape and replace invalid UTF-8 so JSON stays valid.
pub fn jsonStrLossy(list: *std.ArrayList(u8), a: Allocator, s: []const u8) !void {
    if (std.unicode.utf8ValidateSlice(s)) return jsonStr(list, a, s);
    var tmp: std.ArrayList(u8) = .empty;
    defer tmp.deinit(a);
    for (s) |ch| try tmp.append(a, if (ch < 0x80) ch else '?');
    return jsonStr(list, a, tmp.items);
}

/// Redact obvious secrets in log text (key=..., token, password, Bearer).
pub fn redact(a: Allocator, s: []const u8) ![]u8 {
    var out: std.ArrayList(u8) = .empty;
    var i: usize = 0;
    const keys = [_][]const u8{ "password", "passwd", "token", "secret", "api_key", "apikey", "authorization", "bearer ", "xai-", "sk-" };
    outer: while (i < s.len) {
        for (keys) |k| {
            if (i + k.len <= s.len and std.ascii.eqlIgnoreCase(s[i .. i + k.len], k)) {
                try out.appendSlice(a, s[i .. i + k.len]);
                i += k.len;
                // keep separator, then mask the value up to whitespace/quote/comma
                while (i < s.len and (s[i] == '=' or s[i] == ':' or s[i] == ' ' or s[i] == '"')) : (i += 1) try out.append(a, s[i]);
                var masked = false;
                while (i < s.len and s[i] != ' ' and s[i] != '"' and s[i] != ',' and s[i] != '\n' and s[i] != '&' and s[i] != '}') : (i += 1) masked = true;
                if (masked) try out.appendSlice(a, "[redacted]");
                continue :outer;
            }
        }
        try out.append(a, s[i]);
        i += 1;
    }
    return out.toOwnedSlice(a);
}

pub fn validName(s: []const u8, max: usize) bool {
    if (s.len == 0 or s.len > max) return false;
    for (s) |ch| {
        if (!(std.ascii.isAlphanumeric(ch) or ch == '_' or ch == '-' or ch == '.')) return false;
    }
    return s[0] != '.' and s[0] != '-';
}

pub fn isoTime(buf: []u8, t: i64) []const u8 {
    const es = std.time.epoch.EpochSeconds{ .secs = @intCast(t) };
    const day = es.getEpochDay();
    const yd = day.calculateYearDay();
    const md = yd.calculateMonthDay();
    const ds = es.getDaySeconds();
    return std.fmt.bufPrint(buf, "{d:0>4}-{d:0>2}-{d:0>2}T{d:0>2}:{d:0>2}:{d:0>2}Z", .{ yd.year, md.month.numeric(), md.day_index + 1, ds.getHoursIntoDay(), ds.getMinutesIntoHour(), ds.getSecondsIntoMinute() }) catch "";
}

pub fn millis() i64 {
    var ts: c.timespec = undefined;
    _ = c.clock_gettime(.MONOTONIC, &ts);
    return @as(i64, ts.sec) * 1000 + @divTrunc(@as(i64, ts.nsec), 1_000_000);
}
