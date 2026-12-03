const std = @import("std");
pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize = b.standardOptimizeOption(.{});
    const mod = b.createModule(.{ .root_source_file = b.path("src/main.zig"), .target = target, .optimize = optimize, .link_libc = true });
    const exe = b.addExecutable(.{ .name = "coven", .root_module = mod });
    b.installArtifact(exe);
    const tmod = b.createModule(.{ .root_source_file = b.path("src/auth.zig"), .target = target, .optimize = optimize, .link_libc = true });
    const t = b.addTest(.{ .root_module = tmod });
    const run_t = b.addRunArtifact(t);
    b.step("test", "unit tests").dependOn(&run_t.step);
}
