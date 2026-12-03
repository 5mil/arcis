//! proc.zig — run an allowlisted program (argv only, never a shell) with a timeout.
const std = @import("std");
const c = std.c;
const Allocator = std.mem.Allocator;

pub const Result = struct {
    code: i32, // exit code, or -1 if killed/timeout
    out: []u8, // stdout + stderr (capped)
    timed_out: bool = false,
};

const ENV = [_:null]?[*:0]const u8{ "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "LANG=C.UTF-8", "SYSTEMD_COLORS=0", "SYSTEMD_PAGER=" };

/// argv[0] must be an absolute path.
pub fn run(a: Allocator, argv: []const []const u8, timeout_ms: i64, max_out: usize) !Result {
    if (argv.len == 0 or argv[0].len == 0 or argv[0][0] != '/') return error.BadArgv;
    // Build NUL-terminated argv before fork (no allocation in the child).
    const zargv = try a.alloc(?[*:0]const u8, argv.len + 1);
    for (argv, 0..) |s, i| zargv[i] = (try a.dupeZ(u8, s)).ptr;
    zargv[argv.len] = null;
    const devnull = c.open("/dev/null", .{ .ACCMODE = .RDONLY, .CLOEXEC = true });
    defer _ = c.close(devnull);

    var fds: [2]c.fd_t = undefined;
    if (c.pipe(&fds) != 0) return error.PipeFailed;
    const pid = c.fork();
    if (pid < 0) {
        _ = c.close(fds[0]);
        _ = c.close(fds[1]);
        return error.ForkFailed;
    }
    if (pid == 0) {
        _ = c.dup2(devnull, 0);
        _ = c.dup2(fds[1], 1);
        _ = c.dup2(fds[1], 2);
        _ = c.setsid();
        _ = c.execve(zargv[0].?, @ptrCast(zargv.ptr), &ENV);
        c._exit(127);
    }
    _ = c.close(fds[1]);
    defer _ = c.close(fds[0]);

    var out: std.ArrayList(u8) = .empty;
    const start = @import("util.zig").millis();
    var timed_out = false;
    var buf: [8192]u8 = undefined;
    while (true) {
        const left = timeout_ms - (@import("util.zig").millis() - start);
        if (left <= 0) {
            timed_out = true;
            break;
        }
        var pfd = [_]c.pollfd{.{ .fd = fds[0], .events = c.POLL.IN, .revents = 0 }};
        const pr = c.poll(&pfd, 1, @intCast(@min(left, 1000)));
        if (pr < 0) break;
        if (pr == 0) continue;
        const n = c.read(fds[0], &buf, buf.len);
        if (n <= 0) break;
        if (out.items.len < max_out) try out.appendSlice(a, buf[0..@min(@as(usize, @intCast(n)), max_out - out.items.len)]);
    }
    if (timed_out) _ = c.kill(-pid, .KILL); // whole process group (setsid in child)
    var status: c_int = 0;
    _ = c.waitpid(pid, &status, 0);
    const st: u32 = @bitCast(status);
    const code: i32 = if (timed_out) -1 else if ((st & 0x7f) == 0) @intCast((st >> 8) & 0xff) else -1;
    return .{ .code = code, .out = try out.toOwnedSlice(a), .timed_out = timed_out };
}
