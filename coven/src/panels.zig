//! panels.zig — console modules (one tool registry, per the modules plan §6).
//! Read views + the plan's allowed actions. Risky actions require {"confirm":true}.
//! Never here: wallets, signing, orders, exchange keys, live trading, root shell.
const std = @import("std");
const util = @import("util.zig");
const http = @import("http.zig");
const proc = @import("proc.zig");
const main = @import("main.zig");
const Allocator = std.mem.Allocator;
const Resp = main.Resp;
const List = std.ArrayList(u8);

pub var root: []const u8 = "/opt/coven";
const CATALOG = "/opt/llama/models/catalog.json";
const ENGINE_PORT: u16 = 8080;
const WHISPER_PORT: u16 = 8120;
const PROM_PREFIX = "/coven/prometheus";
const SUDO = "/usr/bin/sudo";
const SYSTEMCTL = "/usr/bin/systemctl";
const PERFORMERS = "/opt/arcis/engine/performers.sh";
const ENGINE_LOG = "/opt/arcis/engine/run/engine.log";
const OLD_VPS_IP = "OLD_VPS";
const BIG_GB: f64 = 12; // "big" = LLM with memory_max_gb >= 12 (gpt-oss-20b, 24B/30B/35B, 14B)

pub const Ctx = struct {
    a: Allocator,
    req: *const http.Request,
    user: []const u8,
    ip: []const u8,
    is_post: bool,
    role: @import("auth.zig").Role,
};

/// Units the console may control (besides llama@<catalog instance>).
const SERVICES = [_]struct { unit: []const u8, verbs: []const []const u8, label: []const u8 }{
    .{ .unit = "arcis-engine", .verbs = &.{"restart"}, .label = "Arcis engine (8080)" },
    .{ .unit = "whisper-server", .verbs = &.{ "start", "stop", "restart" }, .label = "Whisper server (8120)" },
    .{ .unit = "prometheus", .verbs = &.{"restart"}, .label = "Prometheus (9090)" },
    .{ .unit = "prometheus-node-exporter", .verbs = &.{"restart"}, .label = "node_exporter (9100)" },
    .{ .unit = "grafana", .verbs = &.{"restart"}, .label = "Grafana (3000)" },
    .{ .unit = "coven-pull", .verbs = &.{"start"}, .label = "Old-VPS paper data pull" },
};
const STATUS_UNITS = [_][]const u8{ "arcis-engine", "llama@gpt-oss-20b", "whisper-server", "prometheus", "prometheus-node-exporter", "grafana", "coven", "coven-research", "coven-pull.timer", "ssh", "ufw" };

pub fn dispatch(ctx: *const Ctx, sub: []const u8) !Resp {
    const eq = std.mem.eql;
    if (eq(u8, sub, "modules")) return modules(ctx);
    if (eq(u8, sub, "sys")) return sys(ctx);
    if (eq(u8, sub, "service")) return service(ctx);
    if (eq(u8, sub, "models")) return models(ctx);
    // Starts/stops go through coven-bot's model manager (budget, swap, one start at a time, focus mode, audit).
    if (eq(u8, sub, "models/start")) return if (needPost(ctx)) |r| r else botForward(ctx, "admin/models/start");
    if (eq(u8, sub, "models/stop")) return if (needPost(ctx)) |r| r else botForward(ctx, "admin/models/stop");
    if (eq(u8, sub, "models/chat")) return modelChat(ctx);
    if (eq(u8, sub, "engine")) return engine(ctx);
    if (eq(u8, sub, "melos/reset")) return melosReset(ctx);
    if (eq(u8, sub, "melos/pedal")) return melosPedal(ctx);
    if (eq(u8, sub, "tunnel")) return tunnel(ctx);
    if (eq(u8, sub, "paper")) return paper(ctx);
    if (eq(u8, sub, "paper/file")) return paperFile(ctx);
    if (eq(u8, sub, "paper/refresh")) return paperRefresh(ctx);
    if (eq(u8, sub, "whisper")) return whisper(ctx);
    if (eq(u8, sub, "whisper/test")) return whisperTest(ctx);
    if (eq(u8, sub, "logs")) return logs(ctx);
    if (eq(u8, sub, "audit")) return auditTail(ctx);
    if (eq(u8, sub, "metrics")) return metrics(ctx, false);
    if (eq(u8, sub, "metrics/range")) return metrics(ctx, true);
    if (eq(u8, sub, "backtest")) return backtest(ctx);
    if (eq(u8, sub, "research/start")) return researchStart(ctx);
    if (eq(u8, sub, "research/status")) return researchStatus(ctx);
    if (eq(u8, sub, "research/list")) return researchList(ctx);
    if (eq(u8, sub, "research/deep")) return researchDeep(ctx);
    if (eq(u8, sub, "research/library")) return researchLibrary(ctx);
    if (eq(u8, sub, "research/export")) return researchExport(ctx);
    if (eq(u8, sub, "methods/list")) return methodsList(ctx);
    if (eq(u8, sub, "methods/refresh")) return methodsRefresh(ctx);
    if (eq(u8, sub, "methods/deepdive")) return methodsDeepdive(ctx);
    if (eq(u8, sub, "home")) return home(ctx);
    if (std.mem.startsWith(u8, sub, "bot/")) return botForward(ctx, sub["bot/".len..]);
    return main.jsonErr(ctx.a, 404, "unknown api");
}

pub fn auditDetail(a: Allocator, body: []const u8) []const u8 {
    // Record the request body minus anything password-like (password changes never reach here).
    const r = util.redact(a, body) catch return "";
    return r[0..@min(r.len, 240)];
}

fn needPost(ctx: *const Ctx) ?Resp {
    if (!ctx.is_post) return main.jsonErr(ctx.a, 405, "POST only") catch null;
    return null;
}

fn run(ctx: *const Ctx, argv: []const []const u8, timeout_ms: i64) proc.Result {
    return proc.run(ctx.a, argv, timeout_ms, 512 * 1024) catch |e| .{ .code = -2, .out = @constCast(@errorName(e)) };
}

fn okJson(body: []const u8) Resp {
    return .{ .body = body };
}

// ------------------------------------------------------------------ registry
fn modules(ctx: *const Ctx) !Resp {
    _ = ctx;
    return okJson(
        \\{"modules":[
        \\{"id":"sys","name":"System health","risk":"low","actions":["restart allowlisted services (confirm)"]},
        \\{"id":"monitoring","name":"Prometheus + Grafana","risk":"low","actions":["open Grafana / Prometheus through the console proxy"]},
        \\{"id":"models","name":"Models (llama.cpp)","risk":"medium","actions":["start/stop llama@<instance>","one big model at a time","chat test"]},
        \\{"id":"engine","name":"Arcis engine + Melos","risk":"high","actions":["performer password reset (confirm)","pedal moderation","engine restart (confirm)"]},
        \\{"id":"tunnel","name":"Tunnel (old VPS <-> here)","risk":"low","actions":[]},
        \\{"id":"paper","name":"Paper ledgers + desks (old VPS, read only)","risk":"low","actions":["refresh snapshot"]},
        \\{"id":"backtest","name":"Backtest / research queue","risk":"medium","actions":[],"status":"not installed yet"},
        \\{"id":"whisper","name":"Whisper speech-to-text","risk":"low","actions":["start/stop server","transcribe sample"]},
        \\{"id":"logs","name":"Logs (secrets redacted)","risk":"low","actions":[]},
        \\{"id":"audit","name":"Audit log","risk":"low","actions":[]},
        \\{"id":"crspy","name":"Crspy workbench","risk":"tbd","actions":[],"status":"reserved (later task)"},
        \\{"id":"bot","name":"Arcis bot chat","risk":"medium","actions":["chat with local models","read-only status tools","queue research jobs","medical research mode (research only)"]}
        \\],"never":["wallets","signing","sending coins","exchange orders or keys","live trading","root shell"]}
    );
}

// ------------------------------------------------------------------ system
fn meminfo(a: Allocator, key: []const u8) u64 {
    const d = util.readFileAlloc(a, "/proc/meminfo", 65536) catch return 0;
    var it = std.mem.splitScalar(u8, d, '\n');
    while (it.next()) |line| {
        if (std.mem.startsWith(u8, line, key) and line.len > key.len and line[key.len] == ':') {
            var f = std.mem.tokenizeAny(u8, line[key.len + 1 ..], " ");
            return (std.fmt.parseInt(u64, f.next() orelse "0", 10) catch 0) * 1024;
        }
    }
    return 0;
}

const Statvfs = extern struct { bsize: c_ulong, frsize: c_ulong, blocks: u64, bfree: u64, bavail: u64, files: u64, ffree: u64, favail: u64, fsid: c_ulong, flag: c_ulong, namemax: c_ulong, spare: [6]c_int };
extern "c" fn statvfs(path: [*:0]const u8, buf: *Statvfs) c_int;

fn unitStates(ctx: *const Ctx, units: []const []const u8) ![]const u8 {
    var argv: std.ArrayList([]const u8) = .empty;
    try argv.appendSlice(ctx.a, &.{ SYSTEMCTL, "show", "--property=Id,ActiveState,SubState,MainPID,MemoryCurrent,ActiveEnterTimestamp" });
    for (units) |u| try argv.append(ctx.a, u);
    const r = run(ctx, argv.items, 5000);
    // Blocks separated by blank lines.
    var l: List = .empty;
    try l.append(ctx.a, '[');
    var blocks = std.mem.splitSequence(u8, r.out, "\n\n");
    var first = true;
    while (blocks.next()) |blk| {
        if (std.mem.trim(u8, blk, "\n ").len == 0) continue;
        if (!first) try l.append(ctx.a, ',');
        first = false;
        try l.append(ctx.a, '{');
        var lines = std.mem.splitScalar(u8, blk, '\n');
        var f2 = true;
        while (lines.next()) |line| {
            const e = std.mem.indexOfScalar(u8, line, '=') orelse continue;
            if (!f2) try l.append(ctx.a, ',');
            f2 = false;
            try util.jsonStr(&l, ctx.a, line[0..e]);
            try l.append(ctx.a, ':');
            try util.jsonStrLossy(&l, ctx.a, line[e + 1 ..]);
        }
        try l.append(ctx.a, '}');
    }
    try l.append(ctx.a, ']');
    return l.items;
}

fn sys(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const load = util.readFileAlloc(a, "/proc/loadavg", 256) catch "";
    const up = util.readFileAlloc(a, "/proc/uptime", 256) catch "0";
    var sv: Statvfs = undefined;
    var disk_total: u64 = 0;
    var disk_free: u64 = 0;
    if (statvfs("/", &sv) == 0) {
        disk_total = sv.blocks * sv.frsize;
        disk_free = sv.bavail * sv.frsize;
    }
    const units = try unitStates(ctx, &STATUS_UNITS);
    var l: List = .empty;
    try l.print(a, "{{\"load\":", .{});
    try util.jsonStr(&l, a, std.mem.trim(u8, load, "\n"));
    var upf = std.mem.tokenizeScalar(u8, up, ' ');
    try l.print(a, ",\"uptime_s\":{s},\"mem_total\":{d},\"mem_available\":{d},\"swap_total\":{d},\"swap_free\":{d},\"disk_total\":{d},\"disk_free\":{d},\"cpus\":8,\"units\":{s},\"services\":[", .{ upf.next() orelse "0", meminfo(a, "MemTotal"), meminfo(a, "MemAvailable"), meminfo(a, "SwapTotal"), meminfo(a, "SwapFree"), disk_total, disk_free, units });
    for (SERVICES, 0..) |s, i| {
        if (i > 0) try l.append(a, ',');
        try l.print(a, "{{\"unit\":\"{s}\",\"label\":\"{s}\",\"verbs\":[", .{ s.unit, s.label });
        for (s.verbs, 0..) |v, j| try l.print(a, "{s}\"{s}\"", .{ if (j > 0) "," else "", v });
        try l.appendSlice(a, "]}");
    }
    try l.appendSlice(a, "]}");
    return okJson(l.items);
}

const ServiceBody = struct { unit: []const u8 = "", verb: []const u8 = "", confirm: bool = false };
fn service(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const b = main.parseBody(ServiceBody, ctx.a, ctx.req.body) orelse return main.jsonErr(ctx.a, 400, "invalid json");
    for (SERVICES) |s| {
        if (!std.mem.eql(u8, s.unit, b.unit)) continue;
        for (s.verbs) |v| {
            if (!std.mem.eql(u8, v, b.verb)) continue;
            if (!b.confirm and !std.mem.eql(u8, s.unit, "coven-pull")) return main.jsonErr(ctx.a, 428, "confirm required");
            const r = run(ctx, &.{ SUDO, "-n", SYSTEMCTL, v, s.unit }, 60000);
            if (r.code != 0) return main.jsonErr(ctx.a, 500, r.out);
            return okJson("{\"status\":\"ok\"}");
        }
        return main.jsonErr(ctx.a, 403, "verb not allowed for this unit");
    }
    return main.jsonErr(ctx.a, 403, "unit not in allowlist");
}

// ------------------------------------------------------------------ models
const Model = struct { instance: []const u8, port: u16, kind: []const u8, mem_gb: f64, peak_gb: f64, size_gb: f64, license: []const u8, role: []const u8, gen_tps: f64 };

fn num(v: ?std.json.Value) f64 {
    const x = v orelse return 0;
    return switch (x) {
        .float => |f| f,
        .integer => |i| @floatFromInt(i),
        else => 0,
    };
}
fn str(v: ?std.json.Value) []const u8 {
    const x = v orelse return "";
    return switch (x) {
        .string => |s| s,
        else => "",
    };
}

fn loadCatalog(a: Allocator) ![]Model {
    const data = try util.readFileAlloc(a, CATALOG, 4 * 1024 * 1024);
    const v = try std.json.parseFromSliceLeaky(std.json.Value, a, data, .{});
    const arr = v.object.get("models").?.array;
    var out: std.ArrayList(Model) = .empty;
    for (arr.items) |m| {
        const o = m.object;
        const inst = str(o.get("instance"));
        if (!util.validName(inst, 48)) continue;
        try out.append(a, .{ .instance = inst, .port = @intFromFloat(num(o.get("port"))), .kind = str(o.get("kind")), .mem_gb = num(o.get("memory_max_gb")), .peak_gb = num(o.get("peak_rss_gb")), .size_gb = num(o.get("size_gb")), .license = str(o.get("license")), .role = str(o.get("role")), .gen_tps = num(o.get("chat_gen_tps")) });
    }
    return out.items;
}

fn isBig(m: Model) bool {
    return std.mem.eql(u8, m.kind, "llm") and m.mem_gb >= BIG_GB;
}

/// Map instance -> active state from `systemctl list-units llama@*`.
fn llamaStates(ctx: *const Ctx) !std.StringHashMap([]const u8) {
    var map = std.StringHashMap([]const u8).init(ctx.a);
    const r = run(ctx, &.{ SYSTEMCTL, "list-units", "llama@*", "--all", "--no-legend", "--plain", "--no-pager" }, 5000);
    var it = std.mem.splitScalar(u8, r.out, '\n');
    while (it.next()) |line| {
        var f = std.mem.tokenizeScalar(u8, line, ' ');
        const unit = f.next() orelse continue;
        _ = f.next(); // load
        const active = f.next() orelse continue;
        if (!std.mem.startsWith(u8, unit, "llama@") or !std.mem.endsWith(u8, unit, ".service")) continue;
        try map.put(unit["llama@".len .. unit.len - ".service".len], active);
    }
    return map;
}

fn healthOk(a: Allocator, port: u16) bool {
    const r = http.fetch(a, port, "GET", "/health", "", "", 2, 65536) catch return false;
    return r.status == 200;
}

fn models(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const cat = loadCatalog(a) catch return main.jsonErr(a, 500, "catalog unreadable");
    var states = try llamaStates(ctx);
    var l: List = .empty;
    try l.print(a, "{{\"mem_available\":{d},\"big_threshold_gb\":{d},\"models\":[", .{ meminfo(a, "MemAvailable"), BIG_GB });
    for (cat, 0..) |m, i| {
        const st = states.get(m.instance) orelse "inactive";
        const running = std.mem.eql(u8, st, "active") or std.mem.eql(u8, st, "activating");
        const healthy = running and healthOk(a, m.port);
        if (i > 0) try l.append(a, ',');
        try l.print(a, "{{\"instance\":\"{s}\",\"port\":{d},\"kind\":\"{s}\",\"big\":{},\"memory_max_gb\":{d},\"peak_rss_gb\":{d},\"size_gb\":{d},\"gen_tps\":{d},\"state\":\"{s}\",\"healthy\":{},\"license\":", .{ m.instance, m.port, m.kind, isBig(m), m.mem_gb, m.peak_gb, m.size_gb, m.gen_tps, st, healthy });
        try util.jsonStr(&l, a, m.license);
        try l.appendSlice(a, ",\"role\":");
        try util.jsonStrLossy(&l, a, m.role);
        try l.append(a, '}');
    }
    try l.appendSlice(a, "]}");
    return okJson(l.items);
}

const ModelBody = struct { instance: []const u8 = "", swap: bool = false, confirm: bool = false, prompt: []const u8 = "" };

fn findModel(cat: []Model, name: []const u8) ?Model {
    for (cat) |m| if (std.mem.eql(u8, m.instance, name)) return m;
    return null;
}

fn modelStartLegacy(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const a = ctx.a;
    const b = main.parseBody(ModelBody, a, ctx.req.body) orelse return main.jsonErr(a, 400, "invalid json");
    const cat = try loadCatalog(a);
    const m = findModel(cat, b.instance) orelse return main.jsonErr(a, 404, "not in catalog");
    var states = try llamaStates(ctx);
    // One-big-model rule.
    var to_stop: std.ArrayList([]const u8) = .empty;
    var free_after: f64 = @as(f64, @floatFromInt(meminfo(a, "MemAvailable"))) / 1e9;
    for (cat) |o| {
        const st = states.get(o.instance) orelse continue;
        if (!(std.mem.eql(u8, st, "active") or std.mem.eql(u8, st, "activating"))) continue;
        if (std.mem.eql(u8, o.instance, m.instance)) return okJson("{\"status\":\"already running\"}");
        if (isBig(m) and isBig(o)) {
            if (!b.swap) {
                return main.jsonErr(a, 409, try std.fmt.allocPrint(a, "one big model at a time: {s} is running; stop it or use swap", .{o.instance}));
            }
            try to_stop.append(a, o.instance);
            free_after += o.peak_gb;
        }
    }
    if (to_stop.items.len > 0 and !b.confirm) return main.jsonErr(a, 428, "confirm required to swap out the running big model");
    const need = m.peak_gb * 1.1 + 1.0;
    if (free_after < need) return main.jsonErr(a, 409, try std.fmt.allocPrint(a, "not enough RAM: need ~{d:.1} GB, ~{d:.1} GB available after swap", .{ need, free_after }));
    for (to_stop.items) |s| {
        const unit = try std.fmt.allocPrint(a, "llama@{s}", .{s});
        const r = run(ctx, &.{ SUDO, "-n", SYSTEMCTL, "stop", unit }, 60000);
        if (r.code != 0) return main.jsonErr(a, 500, r.out);
    }
    const unit = try std.fmt.allocPrint(a, "llama@{s}", .{m.instance});
    const r = run(ctx, &.{ SUDO, "-n", SYSTEMCTL, "start", unit }, 60000);
    if (r.code != 0) return main.jsonErr(a, 500, r.out);
    var l: List = .empty;
    try l.print(a, "{{\"status\":\"starting\",\"instance\":\"{s}\",\"port\":{d},\"stopped\":[", .{ m.instance, m.port });
    for (to_stop.items, 0..) |s, i| try l.print(a, "{s}\"{s}\"", .{ if (i > 0) "," else "", s });
    try l.appendSlice(a, "]}");
    return okJson(l.items);
}

fn modelStopLegacy(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const a = ctx.a;
    const b = main.parseBody(ModelBody, a, ctx.req.body) orelse return main.jsonErr(a, 400, "invalid json");
    const cat = try loadCatalog(a);
    const m = findModel(cat, b.instance) orelse return main.jsonErr(a, 404, "not in catalog");
    if (std.mem.eql(u8, m.instance, "gpt-oss-20b") and !b.confirm) return main.jsonErr(a, 428, "confirm required: gpt-oss-20b is the default model (Melos bridge, rug desk)");
    const unit = try std.fmt.allocPrint(a, "llama@{s}", .{m.instance});
    const r = run(ctx, &.{ SUDO, "-n", SYSTEMCTL, "stop", unit }, 60000);
    if (r.code != 0) return main.jsonErr(a, 500, r.out);
    return okJson("{\"status\":\"stopped\"}");
}

fn modelChat(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const a = ctx.a;
    const b = main.parseBody(ModelBody, a, ctx.req.body) orelse return main.jsonErr(a, 400, "invalid json");
    const inst = if (b.instance.len == 0) "gpt-oss-20b" else b.instance;
    const cat = try loadCatalog(a);
    const m = findModel(cat, inst) orelse return main.jsonErr(a, 404, "not in catalog");
    if (!std.mem.eql(u8, m.kind, "llm")) return main.jsonErr(a, 400, "chat test is for llm models");
    if (b.prompt.len == 0 or b.prompt.len > 4000) return main.jsonErr(a, 400, "prompt must be 1-4000 chars");
    var body: List = .empty;
    try body.appendSlice(a, "{\"messages\":[{\"role\":\"user\",\"content\":");
    try util.jsonStr(&body, a, b.prompt);
    try body.appendSlice(a, "}],\"max_tokens\":256,\"temperature\":0.7}");
    const t0 = util.millis();
    const r = http.fetch(a, m.port, "POST", "/v1/chat/completions", "Content-Type: application/json\r\n", body.items, 180, 4 * 1024 * 1024) catch |e| return main.jsonErr(a, 502, try std.fmt.allocPrint(a, "model not reachable on 127.0.0.1:{d} ({s}); is it started?", .{ m.port, @errorName(e) }));
    const ms = util.millis() - t0;
    if (r.status != 200) return main.jsonErr(a, 502, r.body[0..@min(r.body.len, 300)]);
    const v = std.json.parseFromSliceLeaky(std.json.Value, a, r.body, .{}) catch return main.jsonErr(a, 502, "bad model reply");
    var content: []const u8 = "";
    var reasoning: []const u8 = "";
    var gen_tps: f64 = 0;
    if (v.object.get("choices")) |ch| if (ch.array.items.len > 0) {
        if (ch.array.items[0].object.get("message")) |msg| {
            content = str(msg.object.get("content"));
            reasoning = str(msg.object.get("reasoning_content"));
        }
    };
    if (v.object.get("timings")) |t| gen_tps = num(t.object.get("predicted_per_second"));
    var l: List = .empty;
    try l.print(a, "{{\"instance\":\"{s}\",\"ms\":{d},\"gen_tps\":{d:.2},\"content\":", .{ inst, ms, gen_tps });
    try util.jsonStrLossy(&l, a, content);
    try l.appendSlice(a, ",\"reasoning\":");
    try util.jsonStrLossy(&l, a, reasoning[0..@min(reasoning.len, 4000)]);
    try l.append(a, '}');
    return okJson(l.items);
}

// ------------------------------------------------------------------ engine + Melos
fn engine(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    var l: List = .empty;
    const h = http.fetch(a, ENGINE_PORT, "GET", "/health", "", "", 3, 1024 * 1024) catch null;
    try l.appendSlice(a, "{\"health\":");
    if (h) |x| {
        try l.print(a, "{{\"status\":{d},\"body\":", .{x.status});
        try util.jsonStrLossy(&l, a, x.body[0..@min(x.body.len, 2000)]);
        try l.append(a, '}');
    } else try l.appendSlice(a, "null");
    const pl = run(ctx, &.{ SUDO, "-n", "-u", "goji", PERFORMERS, "list" }, 10000);
    try l.appendSlice(a, ",\"performers_raw\":");
    try util.jsonStrLossy(&l, a, try util.redact(a, pl.out));
    const pd = http.fetch(a, ENGINE_PORT, "GET", "/api/melos/pedals", "", "", 3, 1024 * 1024) catch null;
    try l.appendSlice(a, ",\"pedals\":");
    if (pd) |x| {
        if (x.status == 200 and x.body.len > 0 and x.body[0] == '{') try l.appendSlice(a, x.body) else try l.appendSlice(a, "null");
    } else try l.appendSlice(a, "null");
    const lg = run(ctx, &.{ SUDO, "-n", "-u", "goji", "/usr/bin/tail", "-n", "150", ENGINE_LOG }, 5000);
    try l.appendSlice(a, ",\"log\":");
    try util.jsonStrLossy(&l, a, try util.redact(a, lg.out));
    try l.print(a, ",\"token_configured\":{}}}", .{util.fileExists(try tokenPath(a))});
    return okJson(l.items);
}

fn tokenPath(a: Allocator) ![]const u8 {
    return std.fmt.allocPrint(a, "{s}/secrets/performer-token", .{root});
}

const ResetBody = struct { name: []const u8 = "", confirm: bool = false };
fn melosReset(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const a = ctx.a;
    const b = main.parseBody(ResetBody, a, ctx.req.body) orelse return main.jsonErr(a, 400, "invalid json");
    if (!util.validName(b.name, 31)) return main.jsonErr(a, 400, "bad performer name");
    if (!b.confirm) return main.jsonErr(a, 428, "confirm required");
    const r = run(ctx, &.{ SUDO, "-n", "-u", "goji", PERFORMERS, "reset", b.name }, 30000);
    var l: List = .empty;
    try l.print(a, "{{\"status\":\"{s}\",\"note\":\"new password written to /opt/arcis/engine/secrets/performers-initial.txt (mode 600) on the new VPS; not shown here\",\"output\":", .{if (r.code == 0) "ok" else "failed"});
    try util.jsonStrLossy(&l, a, try util.redact(a, r.out));
    try l.append(a, '}');
    return .{ .status = if (r.code == 0) 200 else 500, .body = l.items };
}

const PedalBody = struct { id: u32 = 0, action: []const u8 = "" };
fn melosPedal(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const a = ctx.a;
    const b = main.parseBody(PedalBody, a, ctx.req.body) orelse return main.jsonErr(a, 400, "invalid json");
    const actions = [_][]const u8{ "approve", "reject", "activate", "deactivate" };
    var ok = false;
    for (actions) |x| if (std.mem.eql(u8, x, b.action)) {
        ok = true;
    };
    if (!ok) return main.jsonErr(a, 400, "action must be approve|reject|activate|deactivate");
    const tok_raw = util.readFileAlloc(a, try tokenPath(a), 512) catch return main.jsonErr(a, 503, "performer token not configured");
    const tok = std.mem.trim(u8, tok_raw, " \r\n");
    var body: List = .empty;
    try body.print(a, "{{\"id\":{d},\"token\":", .{b.id});
    try util.jsonStr(&body, a, tok);
    try body.append(a, '}');
    const target = try std.fmt.allocPrint(a, "/api/melos/pedals/{s}", .{b.action});
    const r = http.fetch(a, ENGINE_PORT, "POST", target, "Content-Type: application/json\r\n", body.items, 10, 1024 * 1024) catch return main.jsonErr(a, 502, "engine unreachable");
    return .{ .status = r.status, .body = r.body };
}

// ------------------------------------------------------------------ tunnel
fn tunnel(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const ss = run(ctx, &.{ "/usr/bin/ss", "-Htn", "state", "established", "( sport = :22 )" }, 5000);
    var sessions: usize = 0;
    var it = std.mem.splitScalar(u8, ss.out, '\n');
    while (it.next()) |line| {
        if (std.mem.indexOf(u8, line, OLD_VPS_IP) != null) sessions += 1;
    }
    const conf = util.readFileAlloc(a, "/etc/ssh/sshd_config.d/60-arcistunnel.conf", 8192) catch "";
    var permit: []const u8 = "";
    var cl = std.mem.splitScalar(u8, conf, '\n');
    while (cl.next()) |line| {
        const t = std.mem.trim(u8, line, " \t");
        if (std.mem.startsWith(u8, t, "PermitOpen")) permit = t["PermitOpen".len..];
    }
    const snap_log = util.readTailAlloc(a, try std.fmt.allocPrint(a, "{s}/state/oldvps/tunnel.log", .{root}), 4000) catch "";
    var l: List = .empty;
    try l.print(a, "{{\"old_vps\":\"{s}\",\"ssh_sessions_from_old_vps\":{d},\"engine_local_ok\":{},\"console_port\":8070,\"permit_open\":", .{ OLD_VPS_IP, sessions, healthOk(a, ENGINE_PORT) });
    try util.jsonStr(&l, a, std.mem.trim(u8, permit, " "));
    try l.appendSlice(a, ",\"old_vps_tunnel_log_tail\":");
    try util.jsonStrLossy(&l, a, snap_log);
    try l.append(a, '}');
    return okJson(l.items);
}

// ------------------------------------------------------------------ paper (read-only snapshot of the old VPS)
fn snapDir(a: Allocator) ![]const u8 {
    return std.fmt.allocPrint(a, "{s}/state/oldvps", .{root});
}
fn paper(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const summary = util.readFileAlloc(a, try std.fmt.allocPrint(a, "{s}/summary.json", .{try snapDir(a)}), 4 * 1024 * 1024) catch
        return okJson("{\"snapshot\":null,\"note\":\"no snapshot yet; press Refresh\"}");
    return okJson(summary);
}
fn paperFile(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const name = ctx.req.queryParam("name") orelse return main.jsonErr(a, 400, "name required");
    // Only files listed in the snapshot manifest (flat names like paper__state__S1.json).
    if (!util.validName(name, 120)) return main.jsonErr(a, 400, "bad name");
    const dir = try snapDir(a);
    const manifest = util.readFileAlloc(a, try std.fmt.allocPrint(a, "{s}/manifest.txt", .{dir}), 1024 * 1024) catch return main.jsonErr(a, 404, "no snapshot");
    var it = std.mem.splitScalar(u8, manifest, '\n');
    while (it.next()) |line| {
        if (!std.mem.eql(u8, std.mem.trim(u8, line, " \r"), name)) continue;
        const data = util.readTailAlloc(a, try std.fmt.allocPrint(a, "{s}/files/{s}", .{ dir, name }), 200 * 1024) catch return main.jsonErr(a, 404, "missing");
        var l: List = .empty;
        try l.appendSlice(a, "{\"name\":");
        try util.jsonStr(&l, a, name);
        try l.appendSlice(a, ",\"text\":");
        try util.jsonStrLossy(&l, a, data);
        try l.append(a, '}');
        return okJson(l.items);
    }
    return main.jsonErr(a, 404, "not in snapshot");
}
fn paperRefresh(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const r = run(ctx, &.{ SUDO, "-n", SYSTEMCTL, "start", "coven-pull" }, 90000);
    if (r.code != 0) return main.jsonErr(ctx.a, 500, r.out);
    return okJson("{\"status\":\"ok\"}");
}

// ------------------------------------------------------------------ whisper
const WHISPER_BIN = "/opt/llama/whisper.cpp/build/bin/whisper-cli";
const WHISPER_SAMPLE = "/opt/llama/whisper.cpp/samples/jfk.wav";
fn whisper(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const units = try unitStates(ctx, &.{"whisper-server"});
    const up = http.fetch(a, WHISPER_PORT, "GET", "/", "", "", 2, 1024 * 1024) catch null;
    return okJson(try std.fmt.allocPrint(a, "{{\"unit\":{s},\"port\":{d},\"server_up\":{},\"models\":[\"base.en\",\"small\",\"large-v3-turbo-q5_0\"],\"sample\":\"jfk.wav (11 s)\"}}", .{ units, WHISPER_PORT, up != null }));
}
const WhisperBody = struct { model: []const u8 = "base.en" };
fn whisperTest(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const a = ctx.a;
    const b = main.parseBody(WhisperBody, a, ctx.req.body) orelse return main.jsonErr(a, 400, "invalid json");
    const file: []const u8 = if (std.mem.eql(u8, b.model, "small")) "ggml-small.bin" else if (std.mem.eql(u8, b.model, "large-v3-turbo-q5_0")) "ggml-large-v3-turbo-q5_0.bin" else "ggml-base.en.bin";
    const t0 = util.millis();
    // If the server is up, use it (multipart upload of the sample); otherwise run whisper-cli at nice 15.
    if (http.fetch(a, WHISPER_PORT, "GET", "/", "", "", 2, 1024 * 1024)) |_| {
        const wav = try util.readFileAlloc(a, WHISPER_SAMPLE, 8 * 1024 * 1024);
        const boundary = "covenboundary7f3a9";
        var body: List = .empty;
        try body.print(a, "--{s}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"jfk.wav\"\r\nContent-Type: audio/wav\r\n\r\n", .{boundary});
        try body.appendSlice(a, wav);
        try body.print(a, "\r\n--{s}\r\nContent-Disposition: form-data; name=\"response_format\"\r\n\r\ntext\r\n--{s}--\r\n", .{ boundary, boundary });
        const hdr = try std.fmt.allocPrint(a, "Content-Type: multipart/form-data; boundary={s}\r\n", .{boundary});
        const r = http.fetch(a, WHISPER_PORT, "POST", "/inference", hdr, body.items, 120, 1024 * 1024) catch return main.jsonErr(a, 502, "whisper server error");
        var l: List = .empty;
        try l.print(a, "{{\"via\":\"server\",\"ms\":{d},\"text\":", .{util.millis() - t0});
        try util.jsonStrLossy(&l, a, std.mem.trim(u8, r.body, " \r\n"));
        try l.append(a, '}');
        return okJson(l.items);
    } else |_| {}
    const model = try std.fmt.allocPrint(a, "/opt/llama/models/whisper/{s}", .{file});
    const r = run(ctx, &.{ "/usr/bin/nice", "-n", "15", WHISPER_BIN, "-m", model, "-f", WHISPER_SAMPLE, "-nt", "-np", "-t", "4" }, 180000);
    var l: List = .empty;
    try l.print(a, "{{\"via\":\"cli\",\"model\":\"{s}\",\"ms\":{d},\"code\":{d},\"text\":", .{ file, util.millis() - t0, r.code });
    try util.jsonStrLossy(&l, a, std.mem.trim(u8, r.out, " \r\n"));
    try l.append(a, '}');
    return okJson(l.items);
}

// ------------------------------------------------------------------ logs + audit
fn logs(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const src = ctx.req.queryParam("src") orelse "coven";
    var r: proc.Result = undefined;
    if (std.mem.eql(u8, src, "arcis-engine")) {
        r = run(ctx, &.{ SUDO, "-n", "-u", "goji", "/usr/bin/tail", "-n", "150", ENGINE_LOG }, 5000);
    } else if (std.mem.eql(u8, src, "old-vps-tunnel")) {
        const t = util.readTailAlloc(a, try std.fmt.allocPrint(a, "{s}/state/oldvps/tunnel.log", .{root}), 20000) catch "";
        r = .{ .code = 0, .out = @constCast(t) };
    } else {
        const allowed = [_][]const u8{ "coven", "coven-pull", "prometheus", "prometheus-node-exporter", "grafana", "whisper-server", "ssh", "arcis-engine-journal" };
        var ok = false;
        for (allowed) |x| if (std.mem.eql(u8, x, src)) {
            ok = true;
        };
        var unit: []const u8 = src;
        if (std.mem.eql(u8, src, "arcis-engine-journal")) unit = "arcis-engine";
        if (!ok) {
            // llama@<catalog instance>
            if (!std.mem.startsWith(u8, src, "llama@")) return main.jsonErr(a, 400, "unknown log source");
            const cat = try loadCatalog(a);
            if (findModel(cat, src["llama@".len..]) == null) return main.jsonErr(a, 400, "unknown model");
        }
        r = run(ctx, &.{ "/usr/bin/journalctl", "-u", unit, "-n", "200", "--no-pager", "-o", "short-iso" }, 8000);
    }
    var l: List = .empty;
    try l.appendSlice(a, "{\"src\":");
    try util.jsonStr(&l, a, src);
    try l.appendSlice(a, ",\"text\":");
    try util.jsonStrLossy(&l, a, try util.redact(a, r.out));
    try l.append(a, '}');
    return okJson(l.items);
}

fn auditTail(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const t = util.readTailAlloc(a, main.cfg.audit, 64 * 1024) catch "";
    var l: List = .empty;
    try l.appendSlice(a, "{\"lines\":[");
    var it = std.mem.splitScalar(u8, t, '\n');
    var first = true;
    while (it.next()) |line| {
        if (line.len < 2 or line[0] != '{') continue;
        if (!first) try l.append(a, ',');
        first = false;
        try l.appendSlice(a, line);
    }
    try l.appendSlice(a, "]}");
    return okJson(l.items);
}

// ------------------------------------------------------------------ metrics (Prometheus API passthrough, read only)
fn promqlOk(q: []const u8) bool {
    if (q.len == 0 or q.len > 1500) return false;
    for (q) |ch| {
        if (ch <= ' ' or ch == '#' or ch == '&' or ch >= 0x7f) return false;
    }
    return true;
}
fn metrics(ctx: *const Ctx, range: bool) !Resp {
    const a = ctx.a;
    const q = ctx.req.queryParam("q") orelse return main.jsonErr(a, 400, "q required");
    if (!promqlOk(q)) return main.jsonErr(a, 400, "bad query (send URL-encoded PromQL)");
    var target: []const u8 = undefined;
    if (range) {
        const mins = std.fmt.parseInt(i64, ctx.req.queryParam("mins") orelse "60", 10) catch 60;
        const m = std.math.clamp(mins, 5, 7 * 24 * 60);
        const end = util.now();
        const step = @max(@divTrunc(m * 60, 120), 15);
        target = try std.fmt.allocPrint(a, "{s}/api/v1/query_range?query={s}&start={d}&end={d}&step={d}", .{ PROM_PREFIX, q, end - m * 60, end, step });
    } else target = try std.fmt.allocPrint(a, "{s}/api/v1/query?query={s}", .{ PROM_PREFIX, q });
    const r = http.fetch(a, 9090, "GET", target, "", "", 15, 8 * 1024 * 1024) catch return main.jsonErr(a, 502, "prometheus unavailable");
    return .{ .status = r.status, .body = r.body };
}

// ------------------------------------------------------------------ backtest queue
fn backtest(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const q = "/srv/arcis/research/queue";
    if (!util.fileExists(q)) return okJson("{\"installed\":false,\"note\":\"backtest/research queue is in the modules plan (phase 1) but not installed yet; this panel will list jobs once /srv/arcis/research/queue exists\"}");
    const r = run(ctx, &.{ "/usr/bin/ls", "-la", q }, 3000);
    var l: List = .empty;
    try l.appendSlice(a, "{\"installed\":true,\"listing\":");
    try util.jsonStrLossy(&l, a, r.out);
    try l.append(a, '}');
    return okJson(l.items);
}

// ------------------------------------------------------------------ Arcis research (literature + local LLM only)
// The console only drops a job file and reads status files. The coven-research worker (its own
// systemd unit, the only coven component with egress) does PubMed/Europe PMC + local embed/rerank/LLM.
// No genomics compute anywhere: sequence work stays in the browser.
fn researchDir(a: Allocator, wb: []const u8) ![]const u8 {
    return std.fmt.allocPrint(a, "{s}/data/research/{s}", .{ root, wb });
}
fn validWorkbench(wb: []const u8) bool {
    // "med" = Arcis bot medical research mode (same engine + library API; reserved for the bot chat panel).
    return std.mem.eql(u8, wb, "psc") or std.mem.eql(u8, wb, "vv") or std.mem.eql(u8, wb, "med");
}
fn validStatusWb(wb: []const u8) bool {
    return validWorkbench(wb) or std.mem.eql(u8, wb, "methods");
}
fn wbLabel(wb: []const u8) []const u8 {
    if (std.mem.eql(u8, wb, "med")) return "Arcis bot medical research (research only, not medical advice)";
    return if (std.mem.eql(u8, wb, "psc")) "PSC genome-engineering workbench" else "Varicose veins research workbench";
}

const StartBody = struct { workbench: []const u8 = "", question: []const u8 = "" };
fn researchStart(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const a = ctx.a;
    const b = main.parseBody(StartBody, a, ctx.req.body) orelse return main.jsonErr(a, 400, "invalid json");
    if (!validWorkbench(b.workbench)) return main.jsonErr(a, 400, "unknown workbench");
    const q = std.mem.trim(u8, b.question, " \r\n\t");
    if (q.len < 4 or q.len > 500) return main.jsonErr(a, 400, "question must be 4-500 characters");
    for (q) |ch| if (ch < 0x20 and ch != '\t') return main.jsonErr(a, 400, "control characters not allowed");
    // require gpt-oss up so jobs do not stall on the slow step
    if (!healthOk(a, 8081)) return main.jsonErr(a, 503, "gpt-oss-20b (127.0.0.1:8081) is not up; start it in the Models panel first");
    var idb: [16]u8 = undefined;
    var raw: [8]u8 = undefined;
    util.randomBytes(&raw);
    const id = util.hexEncode(&raw, &idb);
    var tb: [32]u8 = undefined;
    const created = util.isoTime(&tb, util.now());
    const dir = try researchDir(a, b.workbench);
    _ = run(ctx, &.{ "/usr/bin/mkdir", "-p", dir, try std.fmt.allocPrint(a, "{s}/data/research/queue", .{root}) }, 3000);
    // status file (so the UI can poll immediately)
    var sl: List = .empty;
    try sl.appendSlice(a, "{\"id\":\"");
    try sl.appendSlice(a, id);
    try sl.print(a, "\",\"workbench\":\"{s}\",\"status\":\"queued\",\"progress\":0,\"stage\":\"queued\",\"created\":\"{s}\",\"question\":", .{ b.workbench, created });
    try util.jsonStr(&sl, a, q);
    try sl.appendSlice(a, ",\"user\":");
    try util.jsonStr(&sl, a, ctx.user);
    try sl.append(a, '}');
    try util.writeFileAtomic(try std.fmt.allocPrint(a, "{s}/{s}.json", .{ dir, id }), sl.items, 0o600);
    // job file for the worker
    var jl: List = .empty;
    try jl.print(a, "{{\"id\":\"{s}\",\"workbench\":\"{s}\",\"created\":\"{s}\",\"label\":", .{ id, b.workbench, created });
    try util.jsonStr(&jl, a, wbLabel(b.workbench));
    try jl.appendSlice(a, ",\"user\":");
    try util.jsonStr(&jl, a, ctx.user);
    try jl.appendSlice(a, ",\"question\":");
    try util.jsonStr(&jl, a, q);
    try jl.append(a, '}');
    try util.writeFileAtomic(try std.fmt.allocPrint(a, "{s}/data/research/queue/{s}.job.json", .{ root, id }), jl.items, 0o600);
    const worker_up = blk: {
        const r = run(ctx, &.{ SYSTEMCTL, "is-active", "coven-research" }, 3000);
        break :blk std.mem.startsWith(u8, std.mem.trim(u8, r.out, " \n"), "active");
    };
    return .{ .body = try std.fmt.allocPrint(a, "{{\"id\":\"{s}\",\"status\":\"queued\",\"worker_running\":{}}}", .{ id, worker_up }) };
}

fn safeId(id: []const u8) bool {
    if (id.len == 0 or id.len > 32) return false;
    for (id) |ch| if (!std.ascii.isHex(ch)) return false;
    return true;
}
fn researchStatus(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const wb = ctx.req.queryParam("workbench") orelse return main.jsonErr(a, 400, "workbench required");
    const id = ctx.req.queryParam("id") orelse return main.jsonErr(a, 400, "id required");
    if (!validStatusWb(wb) or !safeId(id)) return main.jsonErr(a, 400, "bad params");
    const path = try std.fmt.allocPrint(a, "{s}/{s}.json", .{ try researchDir(a, wb), id });
    const data = util.readFileAlloc(a, path, 8 * 1024 * 1024) catch return main.jsonErr(a, 404, "no such job");
    return .{ .body = data };
}
fn researchList(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const wb = ctx.req.queryParam("workbench") orelse return main.jsonErr(a, 400, "workbench required");
    if (!validWorkbench(wb)) return main.jsonErr(a, 400, "unknown workbench");
    const dir = try researchDir(a, wb);
    // Use ls so we avoid a dir-reading dependency; then read each small status file's head.
    const r = run(ctx, &.{ "/usr/bin/find", dir, "-maxdepth", "1", "-name", "*.json", "-printf", "%f\n" }, 4000);
    var l: List = .empty;
    try l.appendSlice(a, "{\"jobs\":[");
    var it = std.mem.splitScalar(u8, r.out, '\n');
    var first = true;
    while (it.next()) |fn_| {
        const name = std.mem.trim(u8, fn_, " \r");
        if (name.len < 6 or !std.mem.endsWith(u8, name, ".json")) continue;
        const data = util.readFileAlloc(a, try std.fmt.allocPrint(a, "{s}/{s}", .{ dir, name }), 8 * 1024 * 1024) catch continue;
        const v = std.json.parseFromSliceLeaky(std.json.Value, a, data, .{}) catch continue;
        if (v != .object) continue;
        const o = v.object;
        if (!first) try l.append(a, ',');
        first = false;
        try l.print(a, "{{\"id\":{s},\"status\":{s},\"created\":{s},\"question\":{s},\"stage\":{s},\"progress\":{d}}}", .{
            try jstr(a, o.get("id")), try jstr(a, o.get("status")), try jstr(a, o.get("created")),
            try jstr(a, o.get("question")), try jstr(a, o.get("stage")), numOr(o.get("progress")),
        });
    }
    try l.appendSlice(a, "]}");
    return .{ .body = l.items };
}
fn jstr(a: Allocator, v: ?std.json.Value) ![]const u8 {
    var l: List = .empty;
    try util.jsonStrLossy(&l, a, str(v));
    return l.items;
}
fn numOr(v: ?std.json.Value) i64 {
    return @intFromFloat(num(v));
}

// ---- New methods track (shared DNA/RNA methods catalog; read-only compute off-box via worker) ----
fn methodsList(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const path = try std.fmt.allocPrint(a, "{s}/data/research/methods/catalog.json", .{root});
    const data = util.readFileAlloc(a, path, 8 * 1024 * 1024) catch
        return .{ .body = "{\"methods\":[],\"last_refresh\":null}" };
    return .{ .body = data };
}

fn dropMethodsJob(ctx: *const Ctx, kind: []const u8, method: ?[]const u8) !Resp {
    const a = ctx.a;
    var idb: [16]u8 = undefined;
    var raw: [8]u8 = undefined;
    util.randomBytes(&raw);
    const id = util.hexEncode(&raw, &idb);
    var tb: [32]u8 = undefined;
    const created = util.isoTime(&tb, util.now());
    const dir = try std.fmt.allocPrint(a, "{s}/data/research/methods", .{root});
    _ = run(ctx, &.{ "/usr/bin/mkdir", "-p", dir, try std.fmt.allocPrint(a, "{s}/data/research/queue", .{root}) }, 3000);
    // seed status file
    var sl: List = .empty;
    try sl.print(a, "{{\"id\":\"{s}\",\"workbench\":\"methods\",\"kind\":\"{s}\",\"status\":\"queued\",\"progress\":0,\"stage\":\"queued\",\"created\":\"{s}\",\"user\":", .{ id, kind, created });
    try util.jsonStr(&sl, a, ctx.user);
    if (method) |m| {
        try sl.appendSlice(a, ",\"method\":");
        try util.jsonStr(&sl, a, m);
    }
    try sl.append(a, '}');
    try util.writeFileAtomic(try std.fmt.allocPrint(a, "{s}/{s}.json", .{ dir, id }), sl.items, 0o600);
    // job file
    var jl: List = .empty;
    try jl.print(a, "{{\"id\":\"{s}\",\"workbench\":\"methods\",\"kind\":\"{s}\",\"created\":\"{s}\",\"user\":", .{ id, kind, created });
    try util.jsonStr(&jl, a, ctx.user);
    if (method) |m| {
        try jl.appendSlice(a, ",\"method\":");
        try util.jsonStr(&jl, a, m);
    }
    try jl.append(a, '}');
    try util.writeFileAtomic(try std.fmt.allocPrint(a, "{s}/data/research/queue/{s}.job.json", .{ root, id }), jl.items, 0o600);
    const worker_up = blk: {
        const r = run(ctx, &.{ SYSTEMCTL, "is-active", "coven-research" }, 3000);
        break :blk std.mem.startsWith(u8, std.mem.trim(u8, r.out, " \n"), "active");
    };
    return .{ .body = try std.fmt.allocPrint(a, "{{\"id\":\"{s}\",\"status\":\"queued\",\"worker_running\":{}}}", .{ id, worker_up }) };
}

fn methodsRefresh(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    if (!healthOk(ctx.a, 8081)) return main.jsonErr(ctx.a, 503, "gpt-oss-20b (127.0.0.1:8081) is not up; start it in the Models panel first");
    return dropMethodsJob(ctx, "methods_refresh", null);
}

const DeepBody = struct { method: []const u8 = "" };
fn methodsDeepdive(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const a = ctx.a;
    const b = main.parseBody(DeepBody, a, ctx.req.body) orelse return main.jsonErr(a, 400, "invalid json");
    const m = std.mem.trim(u8, b.method, " \r\n\t");
    if (m.len < 2 or m.len > 120) return main.jsonErr(a, 400, "method name must be 2-120 characters");
    for (m) |ch| if (ch < 0x20) return main.jsonErr(a, 400, "control characters not allowed");
    if (!healthOk(a, 8081)) return main.jsonErr(a, 503, "gpt-oss-20b (127.0.0.1:8081) is not up; start it in the Models panel first");
    return dropMethodsJob(ctx, "method_deepdive", m);
}

// ---- Deep multi-model research (role models are parameters; defaults applied in the worker) ----
const WORKER = "/opt/coven/bin/coven-research-worker.py";
const PY = "/usr/bin/python3";

fn validModelName(s: []const u8) bool {
    if (s.len == 0 or s.len > 48) return false;
    for (s) |ch| if (!std.ascii.isAlphanumeric(ch) and ch != '.' and ch != '-' and ch != '_') return false;
    return true;
}

const RoleModels = struct {
    planner: []const u8 = "",
    screener: []const u8 = "",
    synthesizer: []const u8 = "",
    verifier: []const u8 = "",
    embed: []const u8 = "",
    rerank: []const u8 = "",
};
const DeepBody2 = struct { workbench: []const u8 = "", question: []const u8 = "", models: RoleModels = .{} };

fn researchDeep(ctx: *const Ctx) !Resp {
    if (needPost(ctx)) |r| return r;
    const a = ctx.a;
    const b = main.parseBody(DeepBody2, a, ctx.req.body) orelse return main.jsonErr(a, 400, "invalid json");
    if (!validWorkbench(b.workbench)) return main.jsonErr(a, 400, "unknown workbench");
    const q = std.mem.trim(u8, b.question, " \r\n\t");
    if (q.len < 4 or q.len > 500) return main.jsonErr(a, 400, "question must be 4-500 characters");
    for (q) |ch| if (ch < 0x20 and ch != '\t') return main.jsonErr(a, 400, "control characters not allowed");
    var empty_cat = [_]Model{};
    const cat = loadCatalog(a) catch empty_cat[0..];
    // Validate each supplied role model against the catalog (empty = use worker default).
    var ml: List = .empty;
    try ml.append(a, '{');
    var first = true;
    const roles = [_]struct { n: []const u8, v: []const u8 }{
        .{ .n = "planner", .v = b.models.planner },   .{ .n = "screener", .v = b.models.screener },
        .{ .n = "synthesizer", .v = b.models.synthesizer }, .{ .n = "verifier", .v = b.models.verifier },
        .{ .n = "embed", .v = b.models.embed },       .{ .n = "rerank", .v = b.models.rerank },
    };
    for (roles) |r| {
        if (r.v.len == 0) continue;
        if (!validModelName(r.v) or findModel(cat, r.v) == null)
            return main.jsonErr(a, 400, try std.fmt.allocPrint(a, "unknown model for {s}: {s}", .{ r.n, r.v }));
        if (!first) try ml.append(a, ',');
        first = false;
        try ml.print(a, "\"{s}\":\"{s}\"", .{ r.n, r.v });
    }
    try ml.append(a, '}');
    if (!healthOk(a, 8081)) return main.jsonErr(a, 503, "gpt-oss-20b (127.0.0.1:8081) is not up; start it in the Models panel first");
    return dropJob(ctx, b.workbench, q, "deep", ml.items);
}

// Generic job dropper (used by deep). qa path keeps its own dropper for back-compat.
fn dropJob(ctx: *const Ctx, wb: []const u8, q: []const u8, kind: []const u8, models_json: []const u8) !Resp {
    const a = ctx.a;
    var idb: [16]u8 = undefined;
    var raw: [8]u8 = undefined;
    util.randomBytes(&raw);
    const id = util.hexEncode(&raw, &idb);
    var tb: [32]u8 = undefined;
    const created = util.isoTime(&tb, util.now());
    const dir = try researchDir(a, wb);
    _ = run(ctx, &.{ "/usr/bin/mkdir", "-p", dir, try std.fmt.allocPrint(a, "{s}/data/research/queue", .{root}) }, 3000);
    var sl: List = .empty;
    try sl.print(a, "{{\"id\":\"{s}\",\"workbench\":\"{s}\",\"kind\":\"{s}\",\"status\":\"queued\",\"progress\":0,\"stage\":\"queued\",\"created\":\"{s}\",\"question\":", .{ id, wb, kind, created });
    try util.jsonStr(&sl, a, q);
    try sl.appendSlice(a, ",\"user\":");
    try util.jsonStr(&sl, a, ctx.user);
    try sl.print(a, ",\"models\":{s}}}", .{models_json});
    try util.writeFileAtomic(try std.fmt.allocPrint(a, "{s}/{s}.json", .{ dir, id }), sl.items, 0o600);
    var jl: List = .empty;
    try jl.print(a, "{{\"id\":\"{s}\",\"workbench\":\"{s}\",\"kind\":\"{s}\",\"created\":\"{s}\",\"user\":", .{ id, wb, kind, created });
    try util.jsonStr(&jl, a, ctx.user);
    try jl.appendSlice(a, ",\"question\":");
    try util.jsonStr(&jl, a, q);
    try jl.print(a, ",\"models\":{s}}}", .{models_json});
    try util.writeFileAtomic(try std.fmt.allocPrint(a, "{s}/data/research/queue/{s}.job.json", .{ root, id }), jl.items, 0o600);
    const worker_up = blk: {
        const r = run(ctx, &.{ SYSTEMCTL, "is-active", "coven-research" }, 3000);
        break :blk std.mem.startsWith(u8, std.mem.trim(u8, r.out, " \n"), "active");
    };
    return .{ .body = try std.fmt.allocPrint(a, "{{\"id\":\"{s}\",\"status\":\"queued\",\"worker_running\":{}}}", .{ id, worker_up }) };
}

fn researchLibrary(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const wb = ctx.req.queryParam("workbench") orelse return main.jsonErr(a, 400, "workbench required");
    if (!validWorkbench(wb)) return main.jsonErr(a, 400, "unknown workbench");
    const q = ctx.req.queryParam("q") orelse "";
    if (q.len > 200) return main.jsonErr(a, 400, "query too long");
    for (q) |ch| if (ch < 0x20) return main.jsonErr(a, 400, "bad query");
    const r = run(ctx, &.{ PY, WORKER, "search", wb, q }, 60000);
    if (r.out.len == 0) return .{ .body = "{\"papers\":[],\"chunks\":[]}" };
    return .{ .body = r.out };
}

fn researchExport(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    const wb = ctx.req.queryParam("workbench") orelse return main.jsonErr(a, 400, "workbench required");
    const id = ctx.req.queryParam("id") orelse return main.jsonErr(a, 400, "id required");
    if (!validStatusWb(wb) or !safeId(id)) return main.jsonErr(a, 400, "bad params");
    const r = run(ctx, &.{ PY, WORKER, "report", wb, id }, 30000);
    const fname = try std.fmt.allocPrint(a, "attachment; filename=\"arcis-research-{s}-{s}.md\"\r\n", .{ wb, id });
    const hdr = try std.fmt.allocPrint(a, "Content-Disposition: {s}", .{fname});
    return .{ .body = r.out, .ctype = "text/markdown; charset=utf-8", .headers = hdr };
}

// ------------------------------------------------------------------ Arcis bot (coven-bot on 127.0.0.1:8072)
// Reached only from here, i.e. after the session (password + TOTP) and, for POST, Origin + CSRF checks in
// main.api(). We pass the signed-in user and a shared forward token (secrets/bot-forward-token, 600) so the
// bot backend refuses anything that did not come through coven auth.
const BOT_PORT: u16 = 8072;
fn botForward(ctx: *const Ctx, rest: []const u8) !Resp {
    const a = ctx.a;
    if (rest.len == 0 or rest.len > 40) return main.jsonErr(a, 404, "unknown bot api");
    for (rest) |ch| if (!(std.ascii.isAlphanumeric(ch) or ch == '/' or ch == '_' or ch == '-')) return main.jsonErr(a, 400, "bad path");
    for (ctx.req.query) |ch| if (ch < 0x21 or ch == 0x7f) return main.jsonErr(a, 400, "bad query");
    const tok_path = try std.fmt.allocPrint(a, "{s}/secrets/bot-forward-token", .{root});
    const tok_raw = util.readFileAlloc(a, tok_path, 256) catch return main.jsonErr(a, 503, "bot backend not installed");
    const tok = std.mem.trim(u8, tok_raw, " \r\n\t");
    if (tok.len < 32 or std.mem.indexOfAny(u8, tok, "\r\n") != null) return main.jsonErr(a, 503, "bot backend not configured");
    const target = if (ctx.req.query.len > 0)
        try std.fmt.allocPrint(a, "/{s}?{s}", .{ rest, ctx.req.query })
    else
        try std.fmt.allocPrint(a, "/{s}", .{rest});
    const hdrs = try std.fmt.allocPrint(a, "Content-Type: application/json\r\nX-Coven-User: {s}\r\nX-Coven-Role: {s}\r\nX-Coven-Forward: {s}\r\n", .{ ctx.user, @tagName(ctx.role), tok });
    const method: []const u8 = if (ctx.is_post) "POST" else "GET";
    const up = http.fetch(a, BOT_PORT, method, target, hdrs, if (ctx.is_post) ctx.req.body else "", 60, 8 * 1024 * 1024) catch
        return main.jsonErr(a, 502, "Arcis bot backend (coven-bot, 127.0.0.1:8072) is not reachable");
    return .{ .status = up.status, .body = up.body };
}

fn botToken(a: Allocator) ![]const u8 {
    const tok_path = try std.fmt.allocPrint(a, "{s}/secrets/bot-forward-token", .{root});
    const tok_raw = try util.readFileAlloc(a, tok_path, 256);
    const tok = std.mem.trim(u8, tok_raw, " \r\n\t");
    if (tok.len < 32 or std.mem.indexOfAny(u8, tok, "\r\n") != null) return error.BadToken;
    return tok;
}

/// Delete a removed member's Arcis bot data (conversations, memory, routines, helpers, uploads) through the
/// bot backend's admin route. Returns a short human-readable result for the audit log.
pub fn botPurge(a: Allocator, admin: []const u8, member: []const u8) ![]const u8 {
    const tok = botToken(a) catch return "bot backend token missing; bot data NOT purged";
    const hdrs = try std.fmt.allocPrint(a, "Content-Type: application/json\r\nX-Coven-User: {s}\r\nX-Coven-Role: admin\r\nX-Coven-Forward: {s}\r\n", .{ if (util.validName(admin, 31)) admin else "cli", tok });
    const body = try std.fmt.allocPrint(a, "{{\"user\":\"{s}\"}}", .{member});
    const up = http.fetch(a, BOT_PORT, "POST", "/admin/purge-user", hdrs, body, 60, 64 * 1024) catch return "bot backend unreachable; bot data NOT purged";
    if (up.status != 200) return try std.fmt.allocPrint(a, "bot purge HTTP {d}: {s}", .{ up.status, up.body[0..@min(up.body.len, 120)] });
    return up.body[0..@min(up.body.len, 300)];
}

/// Services overview for the signed-in user (both roles).
fn home(ctx: *const Ctx) !Resp {
    const a = ctx.a;
    if (ctx.role == .member) return okJson(
        \\{"role":"member","services":[
        \\{"id":"bot","name":"Arcis bot","note":"chat with our own open models; memory, routines, helpers, uploads and voice are private to you"},
        \\{"id":"melos","name":"Melos music","url":"/melos/"},
        \\{"id":"paper","name":"Paper desks","note":"read only; paper trading, nothing can trade"}],
        \\"not_included":["medical research mode","workbenches","server, models admin, engine, tunnel, logs, audit"]}
    );
    _ = a;
    return okJson("{\"role\":\"admin\",\"services\":\"all panels\"}");
}
