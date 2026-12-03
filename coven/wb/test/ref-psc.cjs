var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __commonJS = (cb, mod) => function __require() {
  return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
};
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));
var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

// node_modules/react/cjs/react.production.min.js
var require_react_production_min = __commonJS({
  "node_modules/react/cjs/react.production.min.js"(exports2) {
    "use strict";
    var l = Symbol.for("react.element");
    var n = Symbol.for("react.portal");
    var p = Symbol.for("react.fragment");
    var q = Symbol.for("react.strict_mode");
    var r = Symbol.for("react.profiler");
    var t = Symbol.for("react.provider");
    var u = Symbol.for("react.context");
    var v = Symbol.for("react.forward_ref");
    var w = Symbol.for("react.suspense");
    var x = Symbol.for("react.memo");
    var y = Symbol.for("react.lazy");
    var z = Symbol.iterator;
    function A(a) {
      if (null === a || "object" !== typeof a) return null;
      a = z && a[z] || a["@@iterator"];
      return "function" === typeof a ? a : null;
    }
    var B = { isMounted: function() {
      return false;
    }, enqueueForceUpdate: function() {
    }, enqueueReplaceState: function() {
    }, enqueueSetState: function() {
    } };
    var C = Object.assign;
    var D = {};
    function E(a, b, e) {
      this.props = a;
      this.context = b;
      this.refs = D;
      this.updater = e || B;
    }
    E.prototype.isReactComponent = {};
    E.prototype.setState = function(a, b) {
      if ("object" !== typeof a && "function" !== typeof a && null != a) throw Error("setState(...): takes an object of state variables to update or a function which returns an object of state variables.");
      this.updater.enqueueSetState(this, a, b, "setState");
    };
    E.prototype.forceUpdate = function(a) {
      this.updater.enqueueForceUpdate(this, a, "forceUpdate");
    };
    function F() {
    }
    F.prototype = E.prototype;
    function G(a, b, e) {
      this.props = a;
      this.context = b;
      this.refs = D;
      this.updater = e || B;
    }
    var H = G.prototype = new F();
    H.constructor = G;
    C(H, E.prototype);
    H.isPureReactComponent = true;
    var I = Array.isArray;
    var J = Object.prototype.hasOwnProperty;
    var K = { current: null };
    var L = { key: true, ref: true, __self: true, __source: true };
    function M(a, b, e) {
      var d, c = {}, k = null, h = null;
      if (null != b) for (d in void 0 !== b.ref && (h = b.ref), void 0 !== b.key && (k = "" + b.key), b) J.call(b, d) && !L.hasOwnProperty(d) && (c[d] = b[d]);
      var g = arguments.length - 2;
      if (1 === g) c.children = e;
      else if (1 < g) {
        for (var f = Array(g), m = 0; m < g; m++) f[m] = arguments[m + 2];
        c.children = f;
      }
      if (a && a.defaultProps) for (d in g = a.defaultProps, g) void 0 === c[d] && (c[d] = g[d]);
      return { $$typeof: l, type: a, key: k, ref: h, props: c, _owner: K.current };
    }
    function N(a, b) {
      return { $$typeof: l, type: a.type, key: b, ref: a.ref, props: a.props, _owner: a._owner };
    }
    function O(a) {
      return "object" === typeof a && null !== a && a.$$typeof === l;
    }
    function escape(a) {
      var b = { "=": "=0", ":": "=2" };
      return "$" + a.replace(/[=:]/g, function(a2) {
        return b[a2];
      });
    }
    var P = /\/+/g;
    function Q(a, b) {
      return "object" === typeof a && null !== a && null != a.key ? escape("" + a.key) : b.toString(36);
    }
    function R(a, b, e, d, c) {
      var k = typeof a;
      if ("undefined" === k || "boolean" === k) a = null;
      var h = false;
      if (null === a) h = true;
      else switch (k) {
        case "string":
        case "number":
          h = true;
          break;
        case "object":
          switch (a.$$typeof) {
            case l:
            case n:
              h = true;
          }
      }
      if (h) return h = a, c = c(h), a = "" === d ? "." + Q(h, 0) : d, I(c) ? (e = "", null != a && (e = a.replace(P, "$&/") + "/"), R(c, b, e, "", function(a2) {
        return a2;
      })) : null != c && (O(c) && (c = N(c, e + (!c.key || h && h.key === c.key ? "" : ("" + c.key).replace(P, "$&/") + "/") + a)), b.push(c)), 1;
      h = 0;
      d = "" === d ? "." : d + ":";
      if (I(a)) for (var g = 0; g < a.length; g++) {
        k = a[g];
        var f = d + Q(k, g);
        h += R(k, b, e, f, c);
      }
      else if (f = A(a), "function" === typeof f) for (a = f.call(a), g = 0; !(k = a.next()).done; ) k = k.value, f = d + Q(k, g++), h += R(k, b, e, f, c);
      else if ("object" === k) throw b = String(a), Error("Objects are not valid as a React child (found: " + ("[object Object]" === b ? "object with keys {" + Object.keys(a).join(", ") + "}" : b) + "). If you meant to render a collection of children, use an array instead.");
      return h;
    }
    function S(a, b, e) {
      if (null == a) return a;
      var d = [], c = 0;
      R(a, d, "", "", function(a2) {
        return b.call(e, a2, c++);
      });
      return d;
    }
    function T(a) {
      if (-1 === a._status) {
        var b = a._result;
        b = b();
        b.then(function(b2) {
          if (0 === a._status || -1 === a._status) a._status = 1, a._result = b2;
        }, function(b2) {
          if (0 === a._status || -1 === a._status) a._status = 2, a._result = b2;
        });
        -1 === a._status && (a._status = 0, a._result = b);
      }
      if (1 === a._status) return a._result.default;
      throw a._result;
    }
    var U = { current: null };
    var V = { transition: null };
    var W = { ReactCurrentDispatcher: U, ReactCurrentBatchConfig: V, ReactCurrentOwner: K };
    function X() {
      throw Error("act(...) is not supported in production builds of React.");
    }
    exports2.Children = { map: S, forEach: function(a, b, e) {
      S(a, function() {
        b.apply(this, arguments);
      }, e);
    }, count: function(a) {
      var b = 0;
      S(a, function() {
        b++;
      });
      return b;
    }, toArray: function(a) {
      return S(a, function(a2) {
        return a2;
      }) || [];
    }, only: function(a) {
      if (!O(a)) throw Error("React.Children.only expected to receive a single React element child.");
      return a;
    } };
    exports2.Component = E;
    exports2.Fragment = p;
    exports2.Profiler = r;
    exports2.PureComponent = G;
    exports2.StrictMode = q;
    exports2.Suspense = w;
    exports2.__SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED = W;
    exports2.act = X;
    exports2.cloneElement = function(a, b, e) {
      if (null === a || void 0 === a) throw Error("React.cloneElement(...): The argument must be a React element, but you passed " + a + ".");
      var d = C({}, a.props), c = a.key, k = a.ref, h = a._owner;
      if (null != b) {
        void 0 !== b.ref && (k = b.ref, h = K.current);
        void 0 !== b.key && (c = "" + b.key);
        if (a.type && a.type.defaultProps) var g = a.type.defaultProps;
        for (f in b) J.call(b, f) && !L.hasOwnProperty(f) && (d[f] = void 0 === b[f] && void 0 !== g ? g[f] : b[f]);
      }
      var f = arguments.length - 2;
      if (1 === f) d.children = e;
      else if (1 < f) {
        g = Array(f);
        for (var m = 0; m < f; m++) g[m] = arguments[m + 2];
        d.children = g;
      }
      return { $$typeof: l, type: a.type, key: c, ref: k, props: d, _owner: h };
    };
    exports2.createContext = function(a) {
      a = { $$typeof: u, _currentValue: a, _currentValue2: a, _threadCount: 0, Provider: null, Consumer: null, _defaultValue: null, _globalName: null };
      a.Provider = { $$typeof: t, _context: a };
      return a.Consumer = a;
    };
    exports2.createElement = M;
    exports2.createFactory = function(a) {
      var b = M.bind(null, a);
      b.type = a;
      return b;
    };
    exports2.createRef = function() {
      return { current: null };
    };
    exports2.forwardRef = function(a) {
      return { $$typeof: v, render: a };
    };
    exports2.isValidElement = O;
    exports2.lazy = function(a) {
      return { $$typeof: y, _payload: { _status: -1, _result: a }, _init: T };
    };
    exports2.memo = function(a, b) {
      return { $$typeof: x, type: a, compare: void 0 === b ? null : b };
    };
    exports2.startTransition = function(a) {
      var b = V.transition;
      V.transition = {};
      try {
        a();
      } finally {
        V.transition = b;
      }
    };
    exports2.unstable_act = X;
    exports2.useCallback = function(a, b) {
      return U.current.useCallback(a, b);
    };
    exports2.useContext = function(a) {
      return U.current.useContext(a);
    };
    exports2.useDebugValue = function() {
    };
    exports2.useDeferredValue = function(a) {
      return U.current.useDeferredValue(a);
    };
    exports2.useEffect = function(a, b) {
      return U.current.useEffect(a, b);
    };
    exports2.useId = function() {
      return U.current.useId();
    };
    exports2.useImperativeHandle = function(a, b, e) {
      return U.current.useImperativeHandle(a, b, e);
    };
    exports2.useInsertionEffect = function(a, b) {
      return U.current.useInsertionEffect(a, b);
    };
    exports2.useLayoutEffect = function(a, b) {
      return U.current.useLayoutEffect(a, b);
    };
    exports2.useMemo = function(a, b) {
      return U.current.useMemo(a, b);
    };
    exports2.useReducer = function(a, b, e) {
      return U.current.useReducer(a, b, e);
    };
    exports2.useRef = function(a) {
      return U.current.useRef(a);
    };
    exports2.useState = function(a) {
      return U.current.useState(a);
    };
    exports2.useSyncExternalStore = function(a, b, e) {
      return U.current.useSyncExternalStore(a, b, e);
    };
    exports2.useTransition = function() {
      return U.current.useTransition();
    };
    exports2.version = "18.3.1";
  }
});

// node_modules/react/index.js
var require_react = __commonJS({
  "node_modules/react/index.js"(exports2, module2) {
    "use strict";
    if (true) {
      module2.exports = require_react_production_min();
    } else {
      module2.exports = null;
    }
  }
});

// node_modules/react/cjs/react-jsx-runtime.production.min.js
var require_react_jsx_runtime_production_min = __commonJS({
  "node_modules/react/cjs/react-jsx-runtime.production.min.js"(exports2) {
    "use strict";
    var f = require_react();
    var k = Symbol.for("react.element");
    var l = Symbol.for("react.fragment");
    var m = Object.prototype.hasOwnProperty;
    var n = f.__SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED.ReactCurrentOwner;
    var p = { key: true, ref: true, __self: true, __source: true };
    function q(c, a, g) {
      var b, d = {}, e = null, h = null;
      void 0 !== g && (e = "" + g);
      void 0 !== a.key && (e = "" + a.key);
      void 0 !== a.ref && (h = a.ref);
      for (b in a) m.call(a, b) && !p.hasOwnProperty(b) && (d[b] = a[b]);
      if (c && c.defaultProps) for (b in a = c.defaultProps, a) void 0 === d[b] && (d[b] = a[b]);
      return { $$typeof: k, type: c, key: e, ref: h, props: d, _owner: n.current };
    }
    exports2.Fragment = l;
    exports2.jsx = q;
    exports2.jsxs = q;
  }
});

// node_modules/react/jsx-runtime.js
var require_jsx_runtime = __commonJS({
  "node_modules/react/jsx-runtime.js"(exports2, module2) {
    "use strict";
    if (true) {
      module2.exports = require_react_jsx_runtime_production_min();
    } else {
      module2.exports = null;
    }
  }
});

// <stdin>
var stdin_exports = {};
__export(stdin_exports, {
  default: () => App
});
module.exports = __toCommonJS(stdin_exports);

// src/grok-canvas-shim.tsx
var import_react = __toESM(require_react());
var import_react2 = __toESM(require_react());
var import_jsx_runtime = __toESM(require_jsx_runtime());
var Depth = (0, import_react.createContext)(0);
var InCell = (0, import_react.createContext)(false);
var cx = (...a) => a.filter(Boolean).join(" ");
function useGrokTheme() {
  return {
    font: { mono: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace", sans: "system-ui, sans-serif", code: { fontSize: "12.5px" } },
    text: { primary: "var(--tx)", secondary: "var(--mu)", tertiary: "var(--mu)" },
    dataviz: ["#58a6ff", "#bc8cff", "#3fb950", "#d29922", "#f85149", "#39c5cf"],
    tone: { success: "var(--pos)", warning: "var(--warn)", danger: "var(--neg)" }
  };
}
function Page(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: cx("wb-page", p.width && "wb-w-" + p.width), children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", { className: "wb-title", children: p.title }),
    p.summary ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { className: "wb-summary", children: p.summary }) : null,
    p.children
  ] });
}
function Section(p) {
  const d = (0, import_react.useContext)(Depth);
  const cell2 = (0, import_react.useContext)(InCell);
  const H = cell2 ? "h4" : d === 0 ? "h2" : "h3";
  const head = p.heading ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "wb-sec-head", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)(H, { className: cx("wb-h", cell2 && "wb-h-cell"), children: p.heading }),
    p.actions ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-actions", children: p.actions }) : null
  ] }) : null;
  const body = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Depth.Provider, { value: d + 1, children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(InCell.Provider, { value: false, children: [
    p.caption ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { className: "wb-caption", children: p.caption }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-sec-body", children: p.children })
  ] }) });
  if (p.collapsible && p.heading) {
    return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("details", { className: "wb-section", id: p.id, open: p.defaultOpen, children: [
      /* @__PURE__ */ (0, import_jsx_runtime.jsx)("summary", { children: head }),
      body
    ] });
  }
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", { className: cx("wb-section", d > 0 && "wb-sub"), id: p.id, children: [
    head,
    body
  ] });
}
function Text(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { className: "wb-text", children: p.children });
}
function Callout(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: cx("wb-callout", "wb-tone-" + (p.tone || "info")), children: [
    p.lead ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("strong", { className: "wb-lead", children: p.lead }) : null,
    p.children ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { children: p.children }) : null
  ] });
}
function Rows(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-rows", children: p.rows.map((r, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "wb-row", children: [
    r.lead ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-row-lead", children: r.lead }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "wb-row-main", children: [
      /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "wb-row-title", children: [
        r.title,
        r.status ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { className: cx("wb-status", r.status.tone && "wb-t-" + r.status.tone), children: [
          " ",
          r.status.label
        ] }) : null
      ] }),
      r.detail ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-row-detail", children: r.detail }) : null
    ] }),
    r.meta ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-row-meta", children: r.meta }) : null
  ] }, i)) });
}
function cell(c) {
  if (c && typeof c === "object" && !import_react.default.isValidElement(c) && "text" in c) {
    const o = c;
    return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: o.tone ? "wb-t-" + o.tone : void 0, children: o.text });
  }
  return c;
}
function Table(p) {
  const al = (i) => p.align && p.align[i] === "end" ? "wb-al-end" : void 0;
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-table-wrap", children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", { className: "wb-table", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tr", { children: p.columns.map((c, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", { className: al(i), children: c }, i)) }) }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tbody", { children: p.rows.map((r, ri) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tr", { children: r.map((c, ci) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", { className: cx(al(ci), p.emphasis === ci && "wb-emph"), children: cell(c) }, ci)) }, ri)) })
  ] }) });
}
function items(list, ordered, marker) {
  const L = ordered ? "ol" : "ul";
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(L, { className: cx("wb-list", marker && "wb-m-" + marker), children: list.map(
    (it, i) => typeof it === "string" ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("li", { children: it }, i) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", { children: [
      it.text,
      it.items ? items(it.items, it.bullets === false, void 0) : null
    ] }, i)
  ) });
}
function NumberedList(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: items(p.items, true) });
}
function Steps(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", { className: "wb-steps", children: p.steps.map((s, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", { children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "wb-step-n", children: i + 1 }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
      /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-step-title", children: s.title }),
      s.detail ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-step-detail", children: s.detail }) : null
    ] })
  ] }, i)) });
}
function Properties(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", { className: "wb-props", children: p.items.map((it, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "wb-prop", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: it.label }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: it.value })
  ] }, i)) });
}
function Grid(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: cx("wb-grid", "wb-cols-" + (p.columns || 2), p.plain && "wb-plain"), children: import_react.Children.toArray(p.children).map((c, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-cell", children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(InCell.Provider, { value: true, children: c }) }, i)) });
}
var ov = (o) => typeof o === "string" ? o : o.value;
var ol = (o) => typeof o === "string" ? o : o.label;
function Segmented(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-seg", role: "tablist", children: p.options.map((o) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", { type: "button", role: "tab", "aria-selected": ov(o) === p.value, className: cx("wb-seg-b", ov(o) === p.value && "on"), onClick: () => p.onChange(ov(o)), children: [
    ol(o),
    typeof o !== "string" && o.count !== void 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "wb-count", children: o.count }) : null
  ] }, ov(o))) });
}
function Select(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", { className: "wb-field", children: [
    p.label ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "wb-flabel", children: p.label }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("select", { value: p.value, disabled: p.disabled, onChange: (e) => p.onChange(e.target.value), children: [
      p.placeholder ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", { value: "", disabled: true, children: p.placeholder }) : null,
      p.options.map((o) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", { value: ov(o), children: ol(o) }, ov(o)))
    ] })
  ] });
}
function Input(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", { className: "wb-field", children: [
    p.label ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "wb-flabel", children: p.label }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", { type: p.type || "text", value: p.value, placeholder: p.placeholder, spellCheck: false, onChange: (e) => p.onChange(e.target.value) })
  ] });
}
function Button(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", { type: "button", className: cx("wb-btn", p.variant === "quiet" && "wb-quiet"), disabled: p.disabled, onClick: p.onClick, children: p.label });
}
function LinkCards(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-links", children: p.links.map((l, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", { className: "wb-linkcard", href: /^https?:\/\//.test(l.href) ? l.href : "#", target: "_blank", rel: "noopener noreferrer", children: [
    p.numbered ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "wb-ln", children: i + 1 }) : null,
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "wb-lt", children: l.title }),
    l.site || l.date ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "wb-ls", children: [l.site, l.date].filter(Boolean).join(" \xB7 ") }) : null
  ] }, i)) });
}
function TableOfContents(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", { className: "wb-toc", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-toc-title", children: p.title || "On this page" }),
    p.items.map((it, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", { type: "button", className: cx("wb-toc-i", it.depth && "wb-d" + it.depth), onClick: () => {
      const el = it.id ? document.getElementById(it.id) : null;
      if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    }, children: it.label }, i))
  ] });
}
function Divider(_p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("hr", { className: "wb-hr" });
}
function Bars(p) {
  const max = Math.max(...p.bars.map((b) => b.value), 1e-9);
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-bars", children: p.bars.map((b, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "wb-bar", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "wb-bar-l", children: b.label }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("svg", { className: "wb-bar-svg", viewBox: "0 0 100 10", preserveAspectRatio: "none", "aria-hidden": "true", children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("rect", { x: "0", y: "0", height: "10", width: Math.max(0.5, 100 * b.value / max), className: p.emphasis === i ? "wb-bar-em" : "wb-bar-r" }) }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { className: "wb-bar-v", children: [
      b.display,
      b.meta ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { className: "wb-bar-m", children: [
        " ",
        b.meta
      ] }) : null
    ] })
  ] }, i)) });
}
function Metrics(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-metrics", children: p.metrics.map((m, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { className: "wb-metric", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: cx("wb-mv", m.tone && "wb-t-" + m.tone), children: m.value }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-ml", children: m.label }),
    m.detail ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "wb-md", children: m.detail }) : null
  ] }, i)) });
}

// src/psc.canvas.tsx
var import_jsx_runtime2 = __toESM(require_jsx_runtime());
var TARGETS = [
  {
    gene: "HLA-B*08:01 (AH8.1)",
    variant: "HLA-B*08 allele",
    or: "4.3 (3.0-6.0)",
    orNum: 4.3,
    source: "Hov 2014, PLOS One (figure not re-verified)",
    mechanism: "Class I peptide presentation to CD8 T cells; ancestral 8.1 haplotype shared with many autoimmune diseases",
    tissue: "Antigen-presenting cells, T cells",
    cls: "HLA",
    tract: "Low. Haplotype-wide LD, essential immune gene, no safe knockout target"
  },
  {
    gene: "HLA-DRB1*13:01-DQB1*06:03",
    variant: "class II haplotype",
    or: "4.9 (3.1-7.9)",
    orNum: 4.9,
    source: "Hov 2014, PLOS One (figure not re-verified)",
    mechanism: "Strongest class II risk haplotype; CD4 T cell peptide presentation. Causal peptide unknown",
    tissue: "Antigen-presenting cells",
    cls: "HLA",
    tract: "Low. Antigen unknown, so no defined edit"
  },
  {
    gene: "NOTCH4 region (class III)",
    variant: "rs116212904",
    or: "2.32 (1.80-3.00)",
    orNum: 2.32,
    source: "Hov 2014, PLOS One (figure not re-verified)",
    mechanism: "Independent MHC class III signal after conditioning on HLA-B*08 and DRB1*13:01",
    tissue: "Uncertain",
    cls: "HLA",
    tract: "Low. Causal gene not demarcated"
  },
  {
    gene: "FOXP1",
    variant: "rs80060485",
    or: "1.44 (1.32-1.58)",
    orNum: 1.44,
    source: "Ji 2017, Nat Genet",
    mechanism: "Transcription factor in B and T cell development; first immune-disease association at this locus",
    tissue: "Lymphocytes",
    cls: "T/B cell",
    tract: "Medium. CRISPRi/a dosage work in primary T cells is feasible"
  },
  {
    gene: "MST1 (3p21)",
    variant: "rs3197999",
    or: "1.33 (1.26-1.40)",
    orNum: 1.33,
    source: "Liu 2013, Nat Genet",
    mechanism: "MSP/RON ligand; missense lead variant, eQTL. Epithelial repair and macrophage signalling",
    tissue: "Hepatocytes (MST1 is liver-secreted), macrophages",
    cls: "Epithelial / innate",
    tract: "High for study. Liver-expressed, so LNP or AAV base editing of the missense allele is testable in mice"
  },
  {
    gene: "CD28 (2q33)",
    variant: "rs7426056",
    or: "1.30 (1.23-1.37)",
    orNum: 1.3,
    source: "Liu 2013, Nat Genet",
    mechanism: "T cell costimulation; regulatory variant near CD28/CTLA4/ICOS",
    tissue: "T cells",
    cls: "T/B cell",
    tract: "High ex vivo. CD28 is routinely edited in T cells"
  },
  {
    gene: "IL2 / IL21 (4q27)",
    variant: "rs13140464",
    or: "1.30 (1.21-1.40)",
    orNum: 1.3,
    source: "Liu 2013, Nat Genet",
    mechanism: "IL-2 signalling sets the Treg/Teff balance; replicated independently in a UK cohort",
    tissue: "T cells",
    cls: "T/B cell",
    tract: "High ex vivo. CRISPRa of IL2RA or IL2 locus edits in Tregs"
  },
  {
    gene: "BCL2L11 (2q13)",
    variant: "rs6720394",
    or: "1.29 (1.10-1.51)",
    orNum: 1.29,
    source: "Melum 2011, Nat Genet",
    mechanism: "BIM, apoptosis of autoreactive lymphocytes; dosage-sensitive",
    tissue: "Lymphocytes",
    cls: "T/B cell",
    tract: "Medium. Dosage is the phenotype, so CRISPRi/a fits better than knockout"
  },
  {
    gene: "PSMG1 (21q22)",
    variant: "rs2836883",
    or: "1.28 (1.21-1.36)",
    orNum: 1.28,
    source: "Liu 2013, Nat Genet",
    mechanism: "Intergenic signal; proteasome assembly chaperone is the nearest gene, causal gene unresolved",
    tissue: "Uncertain",
    cls: "Other",
    tract: "Low until the causal gene is nailed down; an enhancer deletion screen is the first step"
  },
  {
    gene: "PRKD2 / STRN4 (19q13)",
    variant: "rs60652743",
    or: "1.25 (1.16-1.34)",
    orNum: 1.25,
    source: "Liu 2013, Nat Genet",
    mechanism: "Protein kinase D2 in lymphocyte activation; region carries open chromatin and eQTL marks",
    tissue: "Lymphocytes",
    cls: "T/B cell",
    tract: "Medium. Small-molecule-tractable kinase, so editing is mainly a validation tool"
  },
  {
    gene: "IL2RA (10p15)",
    variant: "rs4147359",
    or: "1.24 (1.18-1.30)",
    orNum: 1.24,
    source: "Liu 2013, Nat Genet",
    mechanism: "CD25, high-affinity IL-2 receptor; Treg fitness",
    tissue: "Tregs, activated T cells",
    cls: "T/B cell",
    tract: "High ex vivo. CRISPRa and knock-in at IL2RA are established in primary T cells"
  },
  {
    gene: "BACH2 (6q15)",
    variant: "rs56258221",
    or: "1.23 (1.16-1.31)",
    orNum: 1.23,
    source: "Liu 2013, Nat Genet",
    mechanism: "Transcriptional repressor controlling Treg differentiation and T cell exhaustion",
    tissue: "T cells",
    cls: "T/B cell",
    tract: "High ex vivo. Enhancer tiling with CRISPRi is a clean first experiment"
  },
  {
    gene: "UBASH3A (21q22)",
    variant: "rs1893592",
    or: "1.22 (1.15-1.29)",
    orNum: 1.22,
    source: "Ji 2017, Nat Genet",
    mechanism: "Splice-donor variant three bases past exon 10; protective C allele lowers UBASH3A, a negative regulator of TCR signalling",
    tissue: "T cells, B cells",
    cls: "T/B cell",
    tract: "Highest of the non-HLA set. A single A-to-G or G-to-A base edit reproduces the protective allele"
  },
  {
    gene: "MMEL1 / TNFRSF14 (1p36)",
    variant: "rs3748816",
    or: "1.21 (1.14-1.27)",
    orNum: 1.21,
    source: "Liu 2013, Nat Genet",
    mechanism: "eQTL across two candidate genes; TNFRSF14 is an immune checkpoint receptor",
    tissue: "Lymphocytes",
    cls: "T/B cell",
    tract: "Medium. Two candidate genes, so allele-specific CRISPRi first"
  },
  {
    gene: "CCDC88B (11q23)",
    variant: "rs663743",
    or: "1.20 (1.14-1.26)",
    orNum: 1.2,
    source: "Ji 2017, Nat Genet",
    mechanism: "Required for T cell and dendritic cell effector function in mouse inflammation models",
    tissue: "T cells, dendritic cells",
    cls: "T/B cell",
    tract: "Medium-high ex vivo knockout"
  },
  {
    gene: "CLEC16A (16p13)",
    variant: "rs725613",
    or: "1.20 (1.14-1.26)",
    orNum: 1.2,
    source: "Ji 2017, Nat Genet",
    mechanism: "Autophagy and mitophagy regulator; shared with type 1 diabetes and multiple sclerosis",
    tissue: "Lymphocytes, thymic epithelium",
    cls: "Other",
    tract: "Medium. Dosage effects reported, so CRISPRi titration"
  },
  {
    gene: "SH2B3 / ATXN2 (12q24)",
    variant: "rs3184504",
    or: "1.18 (1.12-1.24)",
    orNum: 1.18,
    source: "Liu 2013, Nat Genet",
    mechanism: "LNK, negative regulator of JAK-STAT; classic pleiotropic autoimmune missense variant",
    tissue: "Haematopoietic cells",
    cls: "Other",
    tract: "High for modelling. Missense variant is a clean base-editing target in cell lines"
  },
  {
    gene: "SIK2 (11q23)",
    variant: "rs7937682",
    or: "1.17 (1.11-1.24)",
    orNum: 1.17,
    source: "Liu 2013, Nat Genet",
    mechanism: "Salt-inducible kinase 2; regulates CRTC/CREB and macrophage polarisation",
    tissue: "Myeloid cells, metabolic tissue",
    cls: "Epithelial / innate",
    tract: "Medium. Causal gene within a wide LD block is unproven"
  },
  {
    gene: "HDAC7 (12q13)",
    variant: "rs11168249",
    or: "1.15 (1.10-1.21)",
    orNum: 1.15,
    source: "Liu 2013, Nat Genet",
    mechanism: "Class IIa HDAC controlling thymic negative selection",
    tissue: "Thymocytes, T cells",
    cls: "T/B cell",
    tract: "Medium. Epigenome editing of the locus is the natural probe"
  },
  {
    gene: "CD226 (18q22)",
    variant: "rs1788097",
    or: "1.15 (1.10-1.21)",
    orNum: 1.15,
    source: "Liu 2013, Nat Genet",
    mechanism: "DNAM-1 activating receptor on T and NK cells; competes with TIGIT",
    tissue: "T cells, NK cells",
    cls: "T/B cell",
    tract: "High ex vivo knockout"
  },
  {
    gene: "GPBAR1 / TGR5 (2q35)",
    variant: "rs11554825",
    or: "1.14 (1.03-1.26), p=0.010",
    orNum: 1.14,
    source: "Hov 2010, PLOS One (verified)",
    mechanism: "Membrane bile acid receptor, but the signal sits in a ~65 kb LD block (chr2:218,250,385-218,314,933, GRCh38) spanning ARPC2, GPBAR1, AAMP, TMBIM1 and PNKD, so the causal gene is unresolved",
    tissue: "Cholangiocytes, macrophages",
    cls: "Bile acid",
    tract: "Mechanistically the most attractive, delivery-wise the hardest, and the causal gene is unproven. Restoring or raising cholangiocyte TGR5 needs biliary delivery"
  },
  {
    gene: "FUT2 (19q13)",
    variant: "rs601338 / rs602662",
    or: "suggestive only: 1.15 / 1.14, p about 2e-6",
    orNum: 0,
    source: "Folseraas 2012, J Hepatol (verified)",
    mechanism: "Secretor status; rs601338 W143X truncates FUT2 and strips alpha-1,2-fucosylated glycans from bile duct epithelium, shifting biliary microbial composition. No genome-wide significant PSC odds ratio has been published",
    tissue: "Biliary and gut epithelium",
    cls: "Epithelial / innate",
    tract: "Medium. The nonsense SNP is a textbook base-editing correction target, and the microbiome phenotype is the better-established readout; the risk association itself is suggestive only"
  },
  {
    gene: "NKX2-3 (10q24)",
    variant: "rs7911680",
    or: "0.94 MTAG (p=1.33e-8); 0.88 PSC-only (p=1.28e-5)",
    orNum: 0.94,
    source: "Nat Commun 2023 MTAG, Table 2 (verified)",
    mechanism: "Gut lymphoid tissue and vascular addressin patterning; candidate for the gut-liver lymphocyte homing axis. Significance comes from multi-trait analysis with IBD, so the signal is IBD-driven",
    tissue: "Gut stroma, endothelium",
    cls: "Gut-liver axis",
    tract: "Low-medium. MTAG and cross-disease derived, not an independent genome-wide PSC association; replication p=1.2e-3 only"
  },
  {
    gene: "CARD9 (9q34)",
    variant: "rs4077515 (T allele)",
    orNum: 1.21,
    or: "1.21 (1.07-1.37), P=2.18e-3",
    source: "Janse 2011, Hepatology (verified)",
    mechanism: "Innate sensing of fungal and bacterial ligands. rs4077515 is a strong cis-eQTL for CARD9 (p=5.81e-125), but the ~120 kb 9q34 block also carries GPSM1, SNAPC4, SDCCAG3, PMPCA, INPP5E and KIAA0310",
    tissue: "Myeloid cells, gut epithelium",
    cls: "Gut-liver axis",
    tract: "Medium ex vivo in myeloid cells. Not genome-wide significant (joint P=8.41e-4), so treat as a candidate rather than an established locus"
  }
];
var CLASSES = ["All", "HLA", "T/B cell", "Bile acid", "Epithelial / innate", "Gut-liver axis", "Other"];
var PAM_INFO = {
  NGG: { label: "SpCas9 NGG", enzyme: "SpCas9", len: 3, spacer: 20, side: "down" },
  NG: { label: "SpCas9-NG", enzyme: "SpCas9-NG", len: 2, spacer: 20, side: "down" },
  NNGRRT: { label: "SaCas9 NNGRRT", enzyme: "SaCas9", len: 6, spacer: 21, side: "down" },
  TTTV: { label: "Cas12a TTTV", enzyme: "AsCas12a / LbCas12a", len: 4, spacer: 23, side: "up" },
  // SpRY near-PAMless SpCas9 variant; relaxed NRN (>NYN) PAM. Walton et al., Science 2020 (PMID 32217751).
  NRN: { label: "SpRY NRN (near-PAMless)", enzyme: "SpRY", len: 3, spacer: 20, side: "down" }
};
var IUPAC = {
  A: "A",
  C: "C",
  G: "G",
  T: "T",
  N: "ACGT",
  R: "AG",
  Y: "CT",
  V: "ACG",
  W: "AT",
  S: "CG",
  K: "GT",
  M: "AC"
};
function matchPam(seq, start, pam) {
  if (start < 0 || start + pam.length > seq.length) return false;
  for (let i = 0; i < pam.length; i++) {
    const allowed = IUPAC[pam[i]];
    if (!allowed || allowed.indexOf(seq[start + i]) === -1) return false;
  }
  return true;
}
function revComp(seq) {
  const map = { A: "T", T: "A", G: "C", C: "G", N: "N" };
  let out = "";
  for (let i = seq.length - 1; i >= 0; i--) out += map[seq[i]] || "N";
  return out;
}
function gcOf(seq) {
  if (!seq.length) return 0;
  let n = 0;
  for (const c of seq) if (c === "G" || c === "C") n++;
  return n / seq.length * 100;
}
function heuristic(spacer) {
  const gc = gcOf(spacer);
  let score = 100;
  score -= Math.abs(gc - 50) * 1.2;
  if (spacer.indexOf("TTTT") !== -1) score -= 30;
  if (/(A{5,}|C{5,}|G{5,}|T{5,})/.test(spacer)) score -= 15;
  if (spacer[spacer.length - 1] === "G") score += 5;
  if (gc > 80 || gc < 20) score -= 20;
  const gcSeed = gcOf(spacer.slice(-8));
  if (gcSeed > 75) score -= 8;
  return Math.max(0, Math.min(100, Math.round(score)));
}
function findGuides(raw, pam) {
  const seq = raw.toUpperCase().replace(/[^ACGTN]/g, "");
  if (seq.length < 25) return [];
  const info = PAM_INFO[pam];
  const hits = [];
  const scan = (strandSeq, strand) => {
    for (let i = 0; i < strandSeq.length; i++) {
      if (!matchPam(strandSeq, i, pam)) continue;
      let spacer = "";
      let pos = 0;
      if (info.side === "down") {
        if (i - info.spacer < 0) continue;
        spacer = strandSeq.slice(i - info.spacer, i);
        pos = i - info.spacer;
      } else {
        if (i + info.len + info.spacer > strandSeq.length) continue;
        spacer = strandSeq.slice(i + info.len, i + info.len + info.spacer);
        pos = i + info.len;
      }
      if (spacer.indexOf("N") !== -1) continue;
      const displayPos = strand === "+" ? pos + 1 : strandSeq.length - pos - spacer.length + 1;
      hits.push({
        spacer,
        pam: strandSeq.slice(i, i + info.len),
        pos: displayPos,
        strand,
        gc: Math.round(gcOf(spacer)),
        score: heuristic(spacer)
      });
    }
  };
  scan(seq, "+");
  scan(revComp(seq), "-");
  return hits.sort((a, b) => b.score - a.score);
}
var DEMO = "GTCCCAGGCTGAGGCAGTGACCTTGCTGAACGTGGACAGCCTGGATAACCGGCTGCAGGTGACCAAGGAGTTTGGCCACAGCCTGAGCAACTGCATCGGAGTGCTGAAGTCCCGGTAGCTGAAGGACATCCTGAGCAGAGTGCAGGAGTACCTGAGGCCTGAGGACCTGAGCAAGTGCCTGGTGAGCAAGTTTGAGGGCAAC";
function App() {
  const theme = useGrokTheme();
  const [cls, setCls] = (0, import_react2.useState)("All");
  const [sort, setSort] = (0, import_react2.useState)("effect");
  const [query, setQuery] = (0, import_react2.useState)("");
  const [seq, setSeq] = (0, import_react2.useState)(DEMO);
  const [pam, setPam] = (0, import_react2.useState)("NGG");
  const [orInput, setOrInput] = (0, import_react2.useState)("1.21");
  const [baseline, setBaseline] = (0, import_react2.useState)("0.016");
  const absRisk = (0, import_react2.useMemo)(() => {
    const o = parseFloat(orInput);
    const p0 = parseFloat(baseline) / 100;
    if (!o || !p0 || p0 >= 1 || p0 <= 0) return null;
    const odds1 = p0 / (1 - p0) * o;
    const p1 = odds1 / (1 + odds1);
    return { p1: p1 * 100, delta: (p1 - p0) * 100, per100k: p1 * 1e5, base100k: p0 * 1e5 };
  }, [orInput, baseline]);
  const rows = (0, import_react2.useMemo)(() => {
    let r = TARGETS.filter((t) => cls === "All" ? true : t.cls === cls);
    if (query.trim()) {
      const q = query.trim().toLowerCase();
      r = r.filter(
        (t) => t.gene.toLowerCase().includes(q) || t.variant.toLowerCase().includes(q) || t.mechanism.toLowerCase().includes(q) || t.tissue.toLowerCase().includes(q)
      );
    }
    const sorted = [...r];
    if (sort === "effect") sorted.sort((a, b) => b.orNum - a.orNum);
    else if (sort === "gene") sorted.sort((a, b) => a.gene.localeCompare(b.gene));
    else sorted.sort((a, b) => a.cls.localeCompare(b.cls) || b.orNum - a.orNum);
    return sorted;
  }, [cls, sort, query]);
  const hits = (0, import_react2.useMemo)(() => findGuides(seq, pam), [seq, pam]);
  const cleanSeq = seq.toUpperCase().replace(/[^ACGTN]/g, "");
  const barData = TARGETS.filter((t) => t.orNum >= 1.14).sort((a, b) => b.orNum - a.orNum).slice(0, 10).map((t) => ({ label: t.gene.split(" (")[0], value: t.orNum, display: t.or.split(" ")[0] }));
  const mono = {
    fontFamily: theme.font.mono,
    fontSize: theme.font.code.fontSize
  };
  return /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(
    Page,
    {
      title: "PSC genome-engineering workbench",
      summary: "A research scratchpad for primary sclerosing cholangitis: verified risk loci with their effect sizes, which editing modality fits each target class, the open-source tools you can run today, and an in-browser guide-RNA finder.",
      width: "full",
      children: [
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "warning", lead: "Research and education only", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Nothing here is medical advice or clinical guidance. Every number comes from a published source linked on this page; where evidence is suggestive or contested it is marked as such. No edit described here has been shown to treat PSC in a human." }) }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
          TableOfContents,
          {
            items: [
              { label: "Orientation" },
              { label: "Candidate targets" },
              { label: "Editing strategies by target class" },
              { label: "Delivery: the actual bottleneck" },
              { label: "Open-source toolchain" },
              { label: "Guide-RNA scratchpad" },
              { label: "Effector genes from fine-mapping" },
              { label: "Design workup: UBASH3A and PRKD2" },
              { label: "What 2023-2026 adds" },
              { label: "Novel-inference candidates (session findings)" },
              { label: "Dead ends, overreads and retractions" },
              { label: "Seladelpar and the PSC pipeline" },
              { label: "Learning layer: how to read this page" },
              { label: "Odds ratio to absolute risk", depth: 1 },
              { label: "Open questions" },
              { label: "Next experiments" },
              { label: "Sources" }
            ]
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Orientation", id: "orientation", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Properties,
            {
              items: [
                { label: "Disease", value: "Chronic cholestatic disease of medium and large bile ducts; progressive inflammation, fibrosis, biliary strictures" },
                { label: "Comorbidity", value: "About 75% of patients have inflammatory bowel disease, predominantly ulcerative colitis" },
                { label: "Genetic architecture", value: "MHC dominates by orders of magnitude; roughly 19-23 non-HLA loci of modest effect (OR about 1.15-1.44)" },
                { label: "Genetic correlation", value: "rG 0.29 with ulcerative colitis, 0.04 with Crohn disease (Ji 2017)" },
                { label: "Approved disease-modifying therapy", value: "None. Liver transplant is the only life-prolonging intervention in advanced disease" }
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Four mechanistic threads run through PSC: an adaptive immune component anchored in HLA class I and II, bile acid homeostasis and cholangiocyte protection (the bicarbonate umbrella, TGR5, CFTR), the gut-liver axis (lymphocyte homing and a shifted biliary microbiome), and cholangiocyte senescence and fibrosis. None of these is proven causal, and the fact that immunosuppression does not reliably work argues against a purely autoimmune model." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "A fifth thread is proposed on this page rather than drawn from the consensus literature: the peribiliary vascular plexus and oxygen delivery to the duct wall. It is labelled as novel inference in the candidates section below, and it rests on a premise (hypoxia in human PSC duct epithelium and peribiliary glands) that a literature check confirmed nobody has yet measured: untested, not refuted." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Why nothing is approved: meta-analyses show ursodeoxycholic acid does not improve survival, histology or cholangiocarcinoma risk, and high-dose UDCA above 28 mg/kg/day worsens outcomes. Trials have been small, with surrogate endpoints (alkaline phosphatase) whose link to hard outcomes is still argued. See https://pmc.ncbi.nlm.nih.gov/articles/PMC11567710/" }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "info", lead: "What this means for an editing program", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "The genetics point at immune cells, where editing is routine ex vivo, while the pathology sits in cholangiocytes, where delivery is unsolved. That mismatch, not guide design, is the hard part of any PSC editing plan." }) })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Candidate targets", id: "targets", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Filter by target class, search any field, and sort. Odds ratios are reported for the lead variant in the named study; they are population association statistics, not causal effect sizes for an edit. Tractability is this page's judgement, not a published score." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Grid, { columns: 3, children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Select, { label: "Target class", options: CLASSES, value: cls, onChange: setCls }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Segmented,
              {
                options: [
                  { value: "effect", label: "Effect size" },
                  { value: "gene", label: "Gene" },
                  { value: "class", label: "Class" }
                ],
                value: sort,
                onChange: setSort
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Input, { label: "Search", value: query, onChange: setQuery, placeholder: "e.g. Treg, splice, bile" })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Locus / gene", "Lead variant", "OR (95% CI)", "Source", "Proposed mechanism", "Tissue of action", "Editing tractability"],
              rows: rows.map((t) => [
                t.gene,
                t.variant,
                t.or,
                t.source,
                t.mechanism,
                t.tissue,
                t.tract
              ])
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Effect sizes for the ten strongest loci with a published odds ratio, largest first." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Bars, { bars: barData, emphasis: 0 }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { lead: "Caveats on this table", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "FUT2 has no genome-wide significant PSC odds ratio in any published study. Folseraas 2012 reports rs602662 OR 1.15 (1.05-1.27, P=1.9e-6), rs601338 OR 1.14 (1.04-1.26, P=2.7e-6) and rs281377 OR 0.88 (0.80-0.97, P=2.1e-6); the GWAS Catalog carries one FUT2 entry for PSC, rs681343-T OR 1.11 (1.06-1.17, p=3e-6) from Ji 2017, and none for rs601338 or rs602662. The better-established FUT2 link is biological: secretor status and rs601338 genotype significantly shift biliary microbial community composition, with loss of alpha-1,2-fucosylated H antigen on bile duct epithelium in non-secretors. NKX2-3 is MTAG and cross-disease derived and IBD-driven. CARD9 rests on rs4077515, OR 1.21, P=2.18e-3, well short of genome-wide significance. The GPBAR1 signal sits in a ~65 kb LD block covering five genes, so TGR5 is not demarcated as causal. The three MHC figures from Hov 2014 were not re-verified against a primary source and are marked accordingly; every other odds ratio in the table was re-checked against the GWAS Catalog this revision." }) })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Editing strategies by target class", id: "strategies", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
          Rows,
          {
            rows: [
              {
                title: "Knockout (Cas9 + NHEJ indels)",
                detail: "Fits loss-of-function hypotheses in immune cells: CD28, CD226, CCDC88B, UBASH3A. Cheap, high efficiency ex vivo, but all-or-nothing and a poor model for the partial dosage shifts most GWAS variants cause.",
                status: { label: "Routine ex vivo", tone: "success" }
              },
              {
                title: "Base editing (CBE and ABE)",
                detail: "The right tool for PSC's coding variants: rs1893592 at the UBASH3A splice donor, rs601338 (W143X) in FUT2, rs3184504 in SH2B3, and the GPBAR1 nonsynonymous panel. Single transitions, no double-strand break. Watch bystander edits in the window and guide-dependent RNA off-targets.",
                status: { label: "Best fit for alleles", tone: "success" }
              },
              {
                title: "Prime editing",
                detail: "Needed where the change is a transversion, an indel, or a precise haplotype swap that base editing cannot write. Lower efficiency in primary cells; use it to install candidate causal alleles in isogenic lines before anything in vivo.",
                status: { label: "Feasible in lines", tone: "warning" }
              },
              {
                title: "CRISPRi / CRISPRa for dosage",
                detail: "Most PSC risk variants are regulatory and act on expression level. dCas9-KRAB and dCas9-VPR titrate BCL2L11, IL2RA, FOXP1 and CLEC16A without touching sequence, and are the natural way to test a dosage hypothesis before committing to an edit.",
                status: { label: "Preferred first probe", tone: "success" }
              },
              {
                title: "Epigenome editing",
                detail: "dCas9-p300 or dCas9-DNMT3A at HDAC7, BACH2 and other enhancer-led loci maps which element carries the signal. Durability in vivo is unproven, so treat it as a mapping tool rather than a therapeutic modality.",
                status: { label: "Mapping tool", tone: "warning" }
              },
              {
                title: "HLA-directed editing",
                detail: "Speculative. The HLA signal is the strongest in PSC but sits on long haplotypes with unknown peptide antigens, and class I and II genes are not safely disposable. No credible editing strategy exists today; the realistic use of HLA genetics here is patient stratification.",
                status: { label: "Speculative", tone: "danger" }
              }
            ]
          }
        ) }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Delivery: the actual bottleneck", id: "delivery", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Grid, { columns: 3, children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Route", "Reported performance"],
              rows: [
                ["AAV-DJ, liver ductal organoids", "43.8% mouse, 64.6% human cholangiocyte transduction; AAV2/8/10 rarely transduced"],
                ["AAV8, neonatal mouse liver in vivo", "11.6% of CK19+ cholangiocytes at P10, 24.4% at P56"],
                ["AAV9 + CBE, adult mouse liver", "63.3% bulk-liver editing at Angptl3"],
                ["mRNA-LNP ABE, mouse and monkey liver", "Periportal and pericentral hepatocytes edited comparably; redosable"]
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Rows,
            {
              rows: [
                {
                  title: "Cholangiocytes",
                  detail: "The disease compartment and the hardest target. Best in vitro evidence is AAV-DJ in ductal organoids; in vivo cholangiocyte transduction in adults is low and mostly shown in neonates. Retrograde biliary infusion and organoid grafting are active research routes, not clinical tools.",
                  status: { label: "Unsolved", tone: "danger" }
                },
                {
                  title: "Hepatocytes",
                  detail: "The one liver cell type with a working clinical route: mRNA-LNP editing is redosable and AAV-delivered base editors reach high efficiencies in mice. Relevant to PSC mainly for liver-secreted targets such as MST1 and for bile acid handling.",
                  status: { label: "Clinically demonstrated route", tone: "success" }
                },
                {
                  title: "Immune cells, ex vivo",
                  detail: "Electroporation of RNP into T cells is mature, so CD28, IL2RA, BACH2, UBASH3A and FOXP1 can all be tested in primary human cells now. The open question is whether a peripheral immune edit changes biliary disease at all.",
                  status: { label: "Available today", tone: "success" }
                }
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Properties,
            {
              items: [
                { label: "Feasible now", value: "Ex vivo immune cell editing; hepatocyte editing in animals; organoid models of every target here" },
                { label: "Plausible, unproven", value: "Durable cholangiocyte editing in an adult liver; organoid-derived biliary grafts" },
                { label: "Speculative", value: "Any in vivo HLA edit; whole-haplotype correction; editing as a PSC therapy in humans" }
              ]
            }
          )
        ] }) }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Open-source toolchain", id: "tools", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Tool", "Use", "Where"],
              rows: [
                ["CRISPOR", "Guide design with specificity and efficiency scores across many genomes", "https://github.com/maximilianh/crisporWebsite"],
                ["CHOPCHOP", "Web and command-line guide design for Cas9, Cas12a, base and prime editing", "https://chopchop.cbu.uib.no/"],
                ["FlashFry", "Fast local off-target discovery over whole genomes, JVM-based", "https://github.com/aaronmck/FlashFry"],
                ["Cas-OFFinder", "Exhaustive PAM and mismatch search with no sequence-length limit", "https://github.com/snugel/cas-offinder"],
                ["CRISPRitz", "Off-target search that accounts for variants and haplotypes, useful for PSC risk haplotypes", "https://github.com/pinellolab/CRISPRitz"],
                ["inDelphi", "Predicts the indel spectrum a Cas9 cut will produce at a site", "https://github.com/maxwshen/inDelphi-model"],
                ["Lindel", "Logistic model of Cas9 repair outcomes from sequence alone", "https://github.com/shendurelab/Lindel"],
                ["FORECasT (SelfTarget)", "Repair-outcome prediction and the analysis code behind it", "https://github.com/felicityallen/SelfTarget"],
                ["BE-Hive predict models", "Base-editing efficiency and bystander outcome prediction per editor", "https://github.com/maxwshen/be_predict_efficiency"],
                ["PrimeDesign", "pegRNA and nicking-guide design for prime editing of any substitution, insertion or deletion", "https://github.com/pinellolab/PrimeDesign"],
                ["PRIDICT", "Deep-learning prediction of prime-editing efficiency for candidate pegRNAs", "https://github.com/uzh-dqbm-cmi/PRIDICT"],
                ["MAGeCK", "Read counting, normalisation and gene-level hit calling for CRISPR screens", "https://github.com/liulab-dfci/MAGeCK"],
                ["MAGeCK-VISPR", "Snakemake pipeline plus visualisation layer over MAGeCK", "https://bitbucket.org/liulab/mageck-vispr"],
                ["CRISPResso2", "Amplicon sequencing analysis of editing outcomes, including base and prime editing modes", "https://github.com/pinellolab/CRISPResso2"],
                ["CRISPRcleanR", "Corrects copy-number bias in screen data before hit calling", "https://github.com/francescojm/CRISPRcleanR"],
                ["Ensembl REST", "Programmatic sequence, transcript, variant and regulatory-feature lookups", "https://rest.ensembl.org"],
                ["UCSC Genome Browser", "Track-level inspection of the loci above, plus the table browser", "https://genome.ucsc.edu"],
                ["gnomAD", "Allele frequencies and constraint, to check an edit is not creating a rare deleterious allele", "https://gnomad.broadinstitute.org"],
                ["Open Targets Platform", "Target-disease evidence aggregation, including PSC associations", "https://platform.opentargets.org"],
                ["GWAS Catalog", "Curated association statistics to re-check every odds ratio on this page", "https://www.ebi.ac.uk/gwas/"]
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Every URL above returned a live page when this Page was written. pegFinder, a prime-editing design server often listed alongside PrimeDesign, was unreachable at check time and is omitted." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Guide-RNA scratchpad", id: "scratchpad", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Paste a DNA sequence, pick a PAM, and candidate protospacers are enumerated in your browser. Nothing is sent anywhere and no genome is consulted, so the score is a crude sequence heuristic (GC distance from 50%, poly-T and homopolymer penalties, a small bonus for a 3' G), not a validated efficiency or off-target prediction. Run real candidates through CRISPOR or Cas-OFFinder against the actual genome before ordering anything." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Grid, { columns: 2, children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Select,
              {
                label: "PAM / enzyme",
                options: [
                  { value: "NGG", label: "SpCas9 (NGG), 20 nt spacer" },
                  { value: "NG", label: "SpCas9-NG (NG), 20 nt spacer" },
                  { value: "NNGRRT", label: "SaCas9 (NNGRRT), 21 nt spacer" },
                  { value: "TTTV", label: "Cas12a (TTTV), 23 nt spacer" },
                  { value: "NRN", label: "SpRY near-PAMless (NRN), 20 nt spacer" }
                ],
                value: pam,
                onChange: (v) => setPam(v)
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Input, { label: "DNA sequence", value: seq, onChange: setSeq, placeholder: "Paste sequence (A/C/G/T)" })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Grid, { columns: 3, children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Properties,
              {
                items: [
                  { label: "Clean length", value: cleanSeq.length + " nt" },
                  { label: "GC content", value: cleanSeq.length ? gcOf(cleanSeq).toFixed(1) + "%" : "-" },
                  { label: "PAM", value: PAM_INFO[pam].label + ", " + (PAM_INFO[pam].side === "down" ? "3' of spacer" : "5' of spacer") },
                  { label: "Candidates found", value: String(hits.length) }
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Properties,
              {
                items: [
                  { label: "Reverse complement", value: cleanSeq.length ? /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)("span", { style: mono, children: [
                    revComp(cleanSeq).slice(0, 300),
                    revComp(cleanSeq).length > 300 ? "..." : ""
                  ] }) : "-" }
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Rows,
              {
                rows: [
                  { title: "Reset to demo sequence", detail: "Loads the placeholder sequence this panel ships with." }
                ]
              }
            )
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Button, { label: "Reset sequence", onClick: () => setSeq(DEMO) }),
          hits.length > 0 ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["#", "Protospacer (5'->3')", "PAM", "Position", "Strand", "GC %", "Heuristic"],
              align: ["start", "start", "start", "end", "start", "end", "end"],
              rows: hits.slice(0, 25).map((h, i) => [
                String(i + 1),
                /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("span", { style: mono, children: h.spacer }),
                /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("span", { style: mono, children: h.pam }),
                String(h.pos),
                h.strand,
                String(h.gc),
                String(h.score)
              ])
            }
          ) : /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Paste at least 25 nucleotides of A, C, G or T to enumerate protospacers for the selected PAM." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Position is 1-based from the start of the cleaned sequence on the strand given; minus-strand positions are reported in the coordinates of the pasted sequence. Only the top 25 candidates by heuristic are listed." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Effector genes from fine-mapping", id: "finemap", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "success", lead: "The strongest current basis for picking an editing target", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Goode et al. 2024 is the first PSC study to name effector genes rather than loci. It builds an eQTL map from six PSC-relevant T-cell subsets drawn from PSC and ulcerative colitis patients (10,459 eGenes, 87% shared across subsets), then colocalises PSC association signals with those eQTLs and fine-maps the loci themselves. An edit aimed at a named effector gene rests on better evidence than one aimed at a lead variant's nearest gene. See https://pmc.ncbi.nlm.nih.gov/articles/PMC11541731/" }) }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Nominated gene", "Locus type", "Evidence", "What it means for an edit"],
              rows: [
                ["UBASH3A", "Non-coding", "Colocalisation with a T-cell eQTL", "Reinforces the splice-donor base edit already first on the experiment list"],
                ["PRKD2", "Non-coding", "Colocalisation with a T-cell eQTL; 14-variant credible set led by rs313839", "Dosage, not knockout, is the phenotype to test"],
                ["ETS2", "Non-coding", "Colocalisation at the 21q22 locus previously labelled PSMG1", "Replaces PSMG1 as the candidate causal gene at 21q22"],
                ["CCDC88B", "Non-coding", "Colocalisation with a monocyte eQTL (PP4 0.85), replicated in multiple sclerosis", "Points the CCDC88B work at myeloid cells, not only T cells"],
                ["SH2B3", "Coding", "Colocalisation at the 12q24 missense locus", "Supports base editing rs3184504 as a clean model"]
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Fine-mapping assigned likely causal variants for about a third of PSC loci, two of them to single-variant resolution. Credible sets ranged from one to sixty-two variants. At 21q22 the most probable causal variant is rs4817988 with 58% posterior probability, ahead of rs2836884 (8%) and rs2836883 (5%), the variant this page's table still lists as the lead." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Design workup: UBASH3A and PRKD2", id: "design", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "warning", lead: "Hypothesis generation for research, not a treatment plan", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Both loci carry odds ratios near 1.2 to 1.3. PSC is polygenic with a dominant MHC component, so correcting one common non-coding variant is not expected to be curative, and nothing below has been tested in a human or an animal model of PSC. These are falsifiable laboratory experiments in primary cells and organoids. Every sequence below came from a live Ensembl REST response retrieved while writing this section, and every guide is an unvalidated candidate with no off-target analysis run. Not clinical guidance." }) }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Coordinates in Goode et al. 2024 are GRCh37 (Chr21:43855067, Chr19:47205707 / rs313839 at 47221557). All coordinates below are GRCh38 as returned by Ensembl REST, so they differ from the paper's." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "UBASH3A (STS-2), 21q22.3", id: "ubash3a", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Properties,
              {
                items: [
                  { label: "Gene", value: "ENSG00000160185, chr21:42,403,447-42,447,684, plus strand, GRCh38 (Ensembl REST lookup/symbol)" },
                  { label: "Canonical transcript", value: "ENST00000319294 (UBASH3A-202), protein-coding, 15 exons, 42,403,902-42,447,684; protein ENSP00000317327, 661 aa; 10 transcripts annotated" },
                  { label: "Protein domains (Ensembl Pfam/InterPro)", value: "Ubiquitin-associated (UBA) domain aa 22-68 (IPR015940); SH3 domain aa 283-336 (IPR001452); histidine phosphatase superfamily clade-1 domain aa 448-612 (IPR013078)" },
                  { label: "Expression, tissue", value: "Human Protein Atlas: tissue enriched, lymphoid tissue 17.6 nTPM; blood cell specificity group enriched, detected in many. GTEx v8 medians: spleen 6.2, whole blood 3.0, terminal ileum 2.9, liver 0.24 TPM" },
                  { label: "Expression, T-cell subsets", value: "Goode 2024 found the eQTL in CD4+ T cells (PP4 99%), T-regulatory (98%), T-memory (100%), CD4+ CCR9- effector-memory (99%), CD4+ CCR9+ effector-memory (100%) and CD8+ CCR9- effector-memory (99%), plus transverse colon (95%) but not sigmoid colon" }
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Sources: https://rest.ensembl.org/lookup/symbol/homo_sapiens/UBASH3A?expand=1 , https://rest.ensembl.org/overlap/translation/ENSP00000317327?type=Pfam , https://www.proteinatlas.org/ENSG00000160185-UBASH3A , https://gtexportal.org/home/gene/UBASH3A , https://pmc.ncbi.nlm.nih.gov/articles/PMC11541731/" }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "success", lead: "Causal variant and direction of effect", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "rs1893592, chr21:42,434,957 (GRCh38), alleles A/C/G, ancestral A, Ensembl consequence splice_donor_region_variant. Exon 10 of ENST00000319294 ends at 42,434,954, so the variant sits at intron 10 position +3, three bases into the donor site, exactly as described. Fine-mapping in the PSC GWAS gave it PP 0.62 in a five-variant credible set; fine-mapping the colocalising CD4+ T-cell eQTL and spliceQTL collapsed the set to this single variant at PP 1.00. Direction: Goode et al. state the risk allele rs1893592*A increases PSC risk by reducing UBASH3A expression across almost all T-cell subtypes, and that the protective C allele gives higher relative expression plus retention of introns 10 and 11. A corrective edit therefore has to raise, not lower, UBASH3A. Lead GWAS OR at this locus is 1.22 (p = 2.42e-12). Sources: https://rest.ensembl.org/variation/human/rs1893592 and https://pmc.ncbi.nlm.nih.gov/articles/PMC11541731/" }) }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "danger", lead: "Direction-of-effect conflict, unresolved", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "The 2025 UBASH3A review reports that in type 1 diabetes, rs1893592 is associated with reduced UBASH3A expression through its splicing effect and that this correlates with decreased T1D risk (p = 2.6e-8), while the T1D risk alleles rs11203203, rs80054410 and rs11203202 increase UBASH3A expression in activated CD4+ T cells. That is the opposite polarity to the PSC result. Part of the discrepancy may be that intron 10/11 retention raises total transcript while lowering functional protein, so transcript-level and protein-level directions can disagree. This matters: it decides whether the corrective edit is CRISPRa or CRISPRi, and it is not settled. Measure protein, not just mRNA. https://pmc.ncbi.nlm.nih.gov/articles/PMC12291370/" }) }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Rows,
              {
                rows: [
                  {
                    title: "Prime editing of rs1893592 A to C",
                    detail: "The definitive test, and the only way to write this allele: A-to-C is a transversion, so neither ABE (A-to-G) nor CBE (C-to-T) can install it. This was stated incorrectly in an earlier revision of this page's experiment list and is corrected here. Prime editing installs the exact protective allele in an isogenic background and tests the causal claim directly. It will not tell you anything about dosage independently of splicing, because the variant changes both.",
                    status: { label: "Required for the allele", tone: "success" }
                  },
                  {
                    title: "CRISPRa at the UBASH3A promoter",
                    detail: "dCas9-VPR or dCas9-SAM raises UBASH3A without touching sequence, which is the right probe if the PSC direction is correct and lower expression drives risk. It tests whether expression level alone changes T-cell behaviour. It does not reproduce the splicing consequence of the variant, so it separates the dosage hypothesis from the isoform hypothesis, which is precisely why it is worth running alongside prime editing.",
                    status: { label: "Cleanest dosage probe", tone: "success" }
                  },
                  {
                    title: "Knockout",
                    detail: "Cas9 indels in exon 2 or the phosphatase domain model complete loss, which no common human allele produces. Useful only as a direction-setting positive control; a knockout phenotype does not validate a variant whose effect is a partial expression shift.",
                    status: { label: "Control only", tone: "warning" }
                  }
                ]
              }
            )
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "PRKD2 (protein kinase D2), 19q13.32", id: "prkd2", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Properties,
              {
                items: [
                  { label: "Gene", value: "ENSG00000105287, chr19:46,673,661-46,717,144, minus strand, GRCh38 (Ensembl REST lookup/symbol)" },
                  { label: "Canonical transcript", value: "ENST00000291281 (PRKD2-201), protein-coding, 18 exons, 46,674,316-46,717,114; protein ENSP00000291281, 878 aa; 22 transcripts annotated" },
                  { label: "Protein domains (Ensembl Pfam/InterPro)", value: "Kinase D ubiquitin-like domain aa 45-127 (IPR057764); two C1 phorbol ester / DAG-binding domains aa 139-189 and 265-314 (IPR002219); pleckstrin homology domain aa 400-473 (IPR001849); protein kinase domain aa 555-807 (IPR000719)" },
                  { label: "Expression, tissue", value: "Human Protein Atlas: low tissue specificity, low immune cell specificity, detected in many. GTEx v8 medians: spleen 79.0, skin 64.3, EBV-transformed lymphocytes 58.4, whole blood 58.3, lung 51.6, liver 8.7 TPM. Broadly expressed, unlike UBASH3A" },
                  { label: "Cell type carrying the eQTL", value: "Monocytes (PP4 94%), plus transverse and sigmoid colon (PP4 94%). Not a T-cell eQTL, despite coming from the same T-cell-focused study" }
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Sources: https://rest.ensembl.org/lookup/symbol/homo_sapiens/PRKD2?expand=1 , https://rest.ensembl.org/overlap/translation/ENSP00000291281?type=Pfam , https://www.proteinatlas.org/ENSG00000105287-PRKD2 , https://gtexportal.org/home/gene/PRKD2 , https://pmc.ncbi.nlm.nih.gov/articles/PMC11541731/" }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "warning", lead: "Causal variant and direction of effect: same direction, much weaker resolution", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "rs313839, chr19:46,718,300 (GRCh38), C/G, minor allele G at MAF 0.106, Ensembl consequence intergenic_variant. On GRCh38 it lies 1,156 bp beyond the 5' end of PRKD2 (the gene is on the minus strand and ends at 46,717,144), consistent with the paper's description of a promoter-overlapping, transcription-factor-bound element, though Ensembl's GRCh38 annotation calls it intergenic rather than intronic. Confidence is much lower than at UBASH3A: the GWAS credible set holds fourteen variants with rs313839 at PP 0.23 and rs112445263 (chr19:46,700,099, intronic, MAF 0.285) at PP 0.20, and the two are in r2 = 0.98 LD, which is why their probabilities are nearly equal. Fine-mapping the monocyte eQTL cut the set to eight but only to PP 0.14 each. Direction is clear even if the variant is not: the PSC risk allele is associated with decreased PRKD2 expression, with colocalising methylation QTLs at cg00838415 and cg08634012 suggesting repression via hypermethylation. A corrective edit again has to raise expression. Lead GWAS OR 1.28 (p = 2.12e-12). Sources: https://rest.ensembl.org/variation/human/rs313839 , https://rest.ensembl.org/variation/human/rs112445263 , https://pmc.ncbi.nlm.nih.gov/articles/PMC11541731/" }) }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Rows,
              {
                rows: [
                  {
                    title: "CRISPRa at the PRKD2 promoter",
                    detail: "The right first experiment here, because the credible set is unresolved and the direction is not. dCas9-VPR in monocytes or iPSC-derived macrophages asks whether raising PRKD2 changes migration and adhesion, without needing to know which of fourteen variants is causal. It will not establish that any particular variant does anything.",
                    status: { label: "First probe", tone: "success" }
                  },
                  {
                    title: "dCas9-TET1 demethylation at cg00838415 / cg08634012",
                    detail: "Directly tests the hypermethylation mechanism the methylation-QTL colocalisation implies. If targeted demethylation raises PRKD2 the proposed mechanism survives; if it does not, the methQTL is a bystander. Durability of epigenome edits in vivo is unproven, so this is a mapping experiment.",
                    status: { label: "Tests the stated mechanism", tone: "success" }
                  },
                  {
                    title: "Prime editing or base editing of rs313839",
                    detail: "Premature. With PP 0.23 there is a roughly three-in-four chance the edited variant is not the causal one, so a null result would be uninterpretable. Worth doing only after a CRISPRa or enhancer-tiling screen narrows the element, or as a tiled panel across the eight-variant eQTL credible set in an isogenic line.",
                    status: { label: "Premature", tone: "danger" }
                  },
                  {
                    title: "Knockout",
                    detail: "PRKD2 is a kinase with available small-molecule inhibitors, so pharmacology answers the loss-of-function question faster and reversibly. Note the direction mismatch: inhibitors model the risk state, not the correction.",
                    status: { label: "Use pharmacology instead", tone: "warning" }
                  }
                ]
              }
            )
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Guide RNA candidates", id: "guides", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "danger", lead: "Unvalidated candidates", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Every protospacer below was computed on a local machine from genomic sequence pulled live from the Ensembl REST sequence endpoint (for example https://rest.ensembl.org/sequence/region/human/21:42434757..42435157 ), by enumerating SpCas9 NGG PAMs on both strands. No off-target search, no specificity score, no efficiency prediction and no experimental validation has been run on any of them. Before ordering anything, run each through Cas-OFFinder (https://github.com/snugel/cas-offinder) for exhaustive genome-wide mismatch and bulge search, and CRISPOR (https://github.com/maximilianh/crisporWebsite) for MIT and CFD specificity plus Doench 2016 efficiency scores. Both are in the toolchain above and both run locally without a sign-in. Coordinates are GRCh38; the cut site is the SpCas9 blunt cut three bases 5' of the PAM." }) }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "UBASH3A, prime editing at rs1893592 (chr21:42,434,957). Prime editing requires the edit to lie 3' of the nick on the nicked strand, which rules out two of the three candidates for the pegRNA role." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Table,
              {
                columns: ["Protospacer 5'-3'", "PAM", "Strand", "Spacer coordinates", "Nick site", "GC", "Role"],
                rows: [
                  ["ATTTTCCAGTCCAGAATTGC", "AGG", "+", "42,434,933-42,434,952", "42,434,949/950", "40%", "pegRNA spacer: edit sits 8 nt 3' of the nick, so a 13-16 nt RTT with a 10-13 nt PBS spans it"],
                  ["CTCAAACATACCTGCAATTC", "TGG", "-", "42,434,946-42,434,965", "42,434,948/949", "40%", "PE3 nicking guide on the opposite strand; edit is 5' of its nick so it cannot carry the RTT"],
                  ["CAGAATTGCAGGTATGTTTG", "AGG", "+", "42,434,944-42,434,963", "42,434,960/961", "40%", "Closest cut to the variant, but the edit is 5' of the nick: usable for a cutting or HDR strategy, not as a pegRNA spacer"]
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "UBASH3A, CRISPRa at the promoter. TSS of ENST00000319294 is chr21:42,403,902 on the plus strand; the window below is roughly -270 to -155, inside the -400 to -50 range where dCas9-VPR and SAM are most effective." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Table,
              {
                columns: ["Protospacer 5'-3'", "PAM", "Strand", "Spacer coordinates", "Approx. position vs TSS", "GC"],
                rows: [
                  ["AAGAATGCGTGAGAGCATGG", "GGG", "-", "42,403,629-42,403,648", "-273 to -254", "50%"],
                  ["TAGGGACTTGGCTAGTATTC", "GGG", "-", "42,403,655-42,403,674", "-247 to -228", "45%"],
                  ["CCACGGGAGTTTGAGGCTAA", "AGG", "-", "42,403,711-42,403,730", "-191 to -172", "55%"],
                  ["CTCCCGTGGTGGAAACAGTT", "AGG", "+", "42,403,722-42,403,741", "-180 to -161", "55%"],
                  ["GTGGTGGAAACAGTTAGGAT", "TGG", "+", "42,403,727-42,403,746", "-175 to -156", "45%"]
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "PRKD2, variant-proximal guides at rs313839 (chr19:46,718,300). Every NGG PAM within 12 bp of the variant falls on the minus strand." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Table,
              {
                columns: ["Protospacer 5'-3'", "PAM", "Strand", "Spacer coordinates", "Nick / cut site", "GC", "Role"],
                rows: [
                  ["GGCCTTGACTTGTCAATCAA", "AGG", "-", "46,718,305-46,718,324", "46,718,307/306", "45%", "pegRNA spacer: on the minus strand the edit lies 7 nt 3' of the nick"],
                  ["TGACTTGTCAATCAAAGGGG", "TGG", "-", "46,718,300-46,718,319", "46,718,302/301", "45%", "Alternative pegRNA spacer, edit 2 nt from the nick; short RTT, test both"],
                  ["GTCAATCAAAGGGGTGGGTG", "GGG", "-", "46,718,294-46,718,313", "46,718,296/295", "55%", "Cutting guide only; the variant is 5' of the nick"]
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "PRKD2, CRISPRa at the promoter. TSS is chr19:46,717,144 on the minus strand, so upstream means higher coordinates. The 200 bp immediately upstream is a CpG island running 75-90% GC with no usable moderate-GC protospacer, so these candidates sit slightly further out." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Table,
              {
                columns: ["Protospacer 5'-3'", "PAM", "Strand", "Spacer coordinates", "Approx. position vs TSS", "GC"],
                rows: [
                  ["CCTCACACCATCCCTTGTCC", "CGG", "-", "46,717,259-46,717,278", "-115 to -134", "60%"],
                  ["ACAAGGGATGGTGTGAGGGA", "TGG", "+", "46,717,261-46,717,280", "-117 to -136", "55%"],
                  ["GCTGTGTTCAGGGAAGGAAC", "TGG", "-", "46,717,304-46,717,323", "-160 to -179", "55%"],
                  ["TCCCTGAACACAGCCAAGCC", "TGG", "+", "46,717,310-46,717,329", "-166 to -185", "60%"],
                  ["AACTTTTCCCTCGGCTGGAC", "AGG", "+", "46,717,339-46,717,358", "-195 to -214", "55%"]
                ]
              }
            )
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Readouts that would support or kill each hypothesis", id: "readouts", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Steps,
            {
              steps: [
                {
                  title: "UBASH3A: cells and stimulus",
                  detail: "Primary human CD4+ T cells from rs1893592 AA homozygous donors, electroporated with prime-editing RNP or transduced with dCas9-VPR plus the promoter guides above, rested, then stimulated with anti-CD3/anti-CD28 beads. Run the matched CD8+ CCR9- effector-memory subset too, since the eQTL is present there at PP 99%."
                },
                {
                  title: "UBASH3A: what to measure",
                  detail: "Editing efficiency and allele fraction by amplicon sequencing analysed in CRISPResso2; UBASH3A transcript level and intron 10/11 retention by RT-qPCR with junction-spanning primers or targeted RNA-seq; UBASH3A protein by western, because the transcript and protein directions may disagree; TCR-proximal signalling by phospho-ZAP-70 and phospho-IkBa flow cytometry; and IL-2 production, which is the readout Ge et al. used to connect UBASH3A to NF-kB in T1D."
                },
                {
                  title: "UBASH3A: what would support the model, and what would kill it",
                  detail: "Supports: installing the protective C allele raises functional UBASH3A, dampens TCR-induced NF-kB signalling and lowers IL-2, and CRISPRa of the promoter reproduces the signalling shift without the splicing change. Kills it: the edit changes splicing as expected but produces no measurable change in signalling or cytokine output, which would mean the eQTL is real and the downstream consequence is not. A CRISPRa-only phenotype with no prime-edit phenotype would mean dosage matters and this variant is not how it is set."
                },
                {
                  title: "PRKD2: cells and stimulus",
                  detail: "Primary human CD14+ monocytes or iPSC-derived macrophages, since the eQTL is a monocyte eQTL, not a T-cell one. Transduce with dCas9-VPR or dCas9-TET1 and the promoter guides above, then challenge with LPS and with a chemotactic gradient (CCL2 transwell or under-agarose migration)."
                },
                {
                  title: "PRKD2: what to measure",
                  detail: "PRKD2 mRNA and protein; CpG methylation at cg00838415 and cg08634012 by targeted bisulphite sequencing, to check the epigenome edit did what it was meant to; monocyte migration and adhesion, the function Goode et al. cite; and cytokine output after LPS. For PSC relevance, co-culture edited macrophages with human biliary organoids and read out organoid barrier integrity."
                },
                {
                  title: "PRKD2: what would support the model, and what would kill it",
                  detail: "Supports: targeted demethylation at the two CpGs raises PRKD2, and raising PRKD2 improves monocyte migration, matching the claim that risk alleles impair migration and tissue repair. Kills it: demethylation succeeds but expression does not move, which makes the methylation QTL a bystander; or PRKD2 is raised and migration is unchanged, which disconnects the eGene from the proposed function."
                },
                {
                  title: "Both: the honest null",
                  detail: "These are odds ratios of 1.22 and 1.28 in a disease whose MHC signal is an order of magnitude stronger. A well-executed experiment can confirm the molecular mechanism of a variant and still say nothing about whether editing it would help a patient. Treat a positive result as validating the gene as a pathway entry point, not as a therapy."
                }
              ]
            }
          ) }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Prior functional work in autoimmunity", id: "priorwork", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Rows,
            {
              rows: [
                {
                  title: "UBASH3A / STS-2 in T-cell receptor signalling",
                  detail: "UBASH3A is one of two STS/TULA family proteins. Its paralogue UBASH3B/STS-1 has potent tyrosine phosphatase activity and dephosphorylates ZAP-70 and Syk, while UBASH3A itself has minimal phosphatase activity in vitro and knocking down the murine homologue produces only a slight rise in ZAP-70 phosphorylation. Its main documented role in T cells is instead ubiquitin-dependent: it attenuates TCR-induced NF-kB signalling at the IkB kinase complex via SH3-domain binding to TAK1 and NEMO, reducing IL-2 production. https://pmc.ncbi.nlm.nih.gov/articles/PMC12291370/",
                  status: { label: "Well characterised", tone: "success" }
                },
                {
                  title: "UBASH3A in type 1 diabetes and other autoimmunity",
                  detail: "Ge et al. 2017 (Diabetes) showed T1D risk alleles rs11203203, rs80054410 and rs11203202 raise UBASH3A expression in activated primary CD4+ T cells and inhibit TCR-induced NF-kB signalling. The same locus is associated with rheumatoid arthritis (rs1893592 in Korean, European and Chinese Han populations), SLE, autoimmune Addison disease (OR 1.40, 1.16-1.68), coeliac disease and IBD; the 2024 PSC fine-mapping confirmed a shared causal variant with coeliac disease (PP4 100%) and T1DM (PP4 82%), with rheumatoid arthritis equivocal, and found no shared causal variant with UC or CD. Ubash3-/- mice show heightened Syk activity and increased ROS downstream of Dectin-1. https://pmc.ncbi.nlm.nih.gov/articles/PMC12291370/",
                  status: { label: "Cross-disease, directions conflict", tone: "warning" }
                },
                {
                  title: "PRKD2 in immune cell function",
                  detail: "PRKD2 is a diacylglycerol-activated serine/threonine kinase with two C1 domains, a PH domain and a kinase domain. Goode et al. cite its role in monocyte migration and adhesion as the reason reduced expression could impair tissue repair in PSC. Loss of PKD2 activity protects against bleomycin-induced dermal fibrosis in mice, and activating PRKD2 variants have been reported in familial systemic sclerosis, so in fibrotic disease the direction runs opposite to the PSC eQTL direction. That tension is unresolved and worth stating. https://pmc.ncbi.nlm.nih.gov/articles/PMC10507682/",
                  status: { label: "Direction conflicts with fibrosis data", tone: "warning" }
                },
                {
                  title: "PRKD2 and cholangiocarcinoma",
                  detail: "Protein kinase D family kinases are oncogenic in cholangiocarcinoma by proteomic and phosphoproteomic profiling, which is directly relevant because cholangiocarcinoma is the malignancy most associated with PSC. Raising PRKD2 as a corrective strategy therefore carries a specific, nameable risk that has to be measured, not assumed away. https://pmc.ncbi.nlm.nih.gov/articles/PMC9562908/",
                  status: { label: "Safety concern for a CRISPRa strategy", tone: "danger" }
                }
              ]
            }
          ) }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { lead: "What could not be verified", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Three things on this page's design workup remain open. The UBASH3A direction-of-effect conflict between the PSC and T1D literature is not resolved by anything retrieved here. Ensembl's GRCh38 annotation calls rs313839 intergenic while Goode et al. describe it as intronic and promoter-overlapping, which may be a build or transcript-model difference and was not reconciled. And no T-cell-subset expression values in TPM for either gene were retrieved: the subset evidence above is colocalisation posterior probabilities from the fine-mapping paper, not expression levels." }) })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "What 2023-2026 adds", id: "recent", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "The table above is built on the 2010-2017 GWAS literature. Four strands of work since then change how some of those entries should be read." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Rows,
            {
              rows: [
                {
                  title: "MTAG multi-trait GWAS, Nature Communications 2023",
                  detail: "Seven new loci (PUS10, QRICH1, MANBA, KCNK17, TNFAIP3, IRF5, NKX2-3, TANGO6) reached significance only by joint analysis with IBD and other autoimmune traits. Four replicated nominally; IRF5 rs3757387 replicated strongly (P=1.39e-8) and showed the highest colocalisation posterior probability. Treat all seven as MTAG-derived, not as independent PSC loci. https://pmc.ncbi.nlm.nih.gov/articles/PMC9958016/",
                  status: { label: "MTAG-derived", tone: "warning" }
                },
                {
                  title: "TWAS, SMR and colocalisation, Int J Surg 2026",
                  detail: "2,871 cases and 12,019 controls. Prioritises MMEL1, FUT2, PRKD2, C4A, HLA-DMA, VARS2 and RPL23AP1 as causal candidates, and implicates FUT2 and HLA-DMA in mediating PSC risk through the gut microbiota. https://europepmc.org/article/MED/41186586",
                  status: { label: "Causal candidates" }
                },
                {
                  title: "NK cell and STAT3 multi-omics, Life 2026",
                  detail: "Prioritises NK cells as the core effector cell type shared by PSC and ulcerative colitis, with STAT3 as the convergent node. Contributes new PSC association rows to the GWAS Catalog, including CLEC16A rs9929994 and IL2RA rs4147359. https://europepmc.org/article/MED/42355477",
                  status: { label: "New cell-type hypothesis" }
                },
                {
                  title: "Single-cell and spatial cholangiocyte studies",
                  detail: "A CD226-NECTIN2 T-cell to cholangiocyte interaction drives bile duct inflammation in NOD.c3c4 mice and is present in human PSC explants, which matters here because CD226 is itself a genome-wide significant PSC locus (rs1788097). Alongside it: conserved ductular-reaction mechanisms across biliary atresia and PSC, macrophage to periductal fibroblast signalling in paediatric PSC, and a 2026 Physiological Reviews synthesis of cholangiocyte biology. https://europepmc.org/article/MED/42833310",
                  status: { label: "Links a locus to the disease cell", tone: "success" }
                }
              ]
            }
          )
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Novel-inference candidates (session findings)", id: "novel", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "warning", lead: "Novel inference, not established science", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Everything in this section is a hypothesis assembled on this page by joining published results that their own authors did not connect. Each sourced premise carries its PMID or link; the join between premises is inference. Each candidate states its weakest link and the experiment that would kill it. None has been tested as stated, and ranking is this page's judgement." }) }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Rank", "Candidate", "Claim", "Sourced premises", "Weakest link", "Kill test", "Prior art"],
              rows: [
                [
                  "N1",
                  "Peribiliary oxygen diffusion distance",
                  "Onion-skin fibrosis starves the duct by pushing its capillaries away from the basement membrane, not by destroying them, making PSC partly a microvascular and oxygen-delivery disease",
                  "Periductal capillaries often preserved but displaced by concentric collagen, vessel loss called probably secondary (PMID 9224746); transplant ischemic strictures show lower microvascular density, hypoxia markers and smaller, less differentiated peribiliary glands, with biliary stem cells needing a glycolytic-to-oxidative switch to mature (PMID 34543480); PSC gland hyperplasia appears in fibrotic large ducts but not in inflamed ducts without fibrosis (PMID 26119688); hypoxia plus TGF-beta drives cholangiocyte EMT in transplant strictures (PMID 42234402)",
                  "Hypoxia markers have never been measured in human PSC duct epithelium or peribiliary glands, and have never been correlated with capillary-to-basement-membrane diffusion distance in stricture versus non-stricture segments. A literature check found no HIF-1-alpha, CA-IX, GLUT1-as-hypoxia-marker or pimonidazole staining of PSC cholangiocytes or peribiliary glands anywhere. The one near-miss is PMID 22271822, which reported nuclear HIF-1-alpha in three PSC livers but only in CD68+ macrophages, neighbouring hepatocytes and alpha-SMA+ myofibroblasts in fibrotic regions, with no cholangiocyte, duct or peribiliary gland staining reported; the sample is tiny and the read qualitative, and the Copple review warns that HIF-1-alpha stabilisation is not itself proof of hypoxia. PMID 34543480, the transplant paper that ran exactly this assay, explicitly excluded PSC patients. Capillary-to-basement-membrane distance remains documented only in the 1994 and 1997 papers on interlobular and large ducts, with no modern hypoxia co-stain, and the displacement finding was in small ducts rather than the hilar ducts where strictures form",
                  "Archived explant tissue: CD31/CD34 with collagen IV for capillary-to-basement-membrane distance against HIF-1-alpha, CA-IX and GLUT1 in epithelium and glands, stricture versus non-stricture segments from the same explant, transplant strictures as positive control. Dies if hypoxia scores are not elevated in stricture segments or do not track diffusion distance",
                  "No PSC trial has tested a vascular or oxygen-delivery agent"
                ],
                [
                  "N2",
                  "FUT2 secretor status x bacterial sialidase",
                  "FUT2 non-secretor status may only matter in bile that carries bacterial sialidase, as a gene-microbe interaction rather than a main effect",
                  "FUT2 non-secretor alleles associate with cholangitis episodes, biliary Candida and dominant stenosis (PMID 24612312); bacterial sialidase abundance in PSC bile tracks worse event-free survival and desialylation makes cholangiocytes more vulnerable to bile acids (medRxiv 10.1101/2024.06.27.24309484, not peer reviewed); cholangiocyte glycans are sialylated structures carrying high alpha-1,2-fucose (PMID 26045275)",
                  "The steric mechanism (fucose caps shielding subterminal sialic acid) is unsourced, and the direction could invert because fucosylated glycans also feed fucose-utilizing bacteria. The plain FUT2-umbrella idea was already proposed in 2015; only the interaction is new",
                  "Genotype rs601338 from stored DNA in the bile cohort behind the preprint and fit survival against sialidase, genotype and their interaction. A null interaction term kills it",
                  "Neither literature cites the other; the sialidase work never mentions FUT2 or fucosylation"
                ],
                [
                  "N3",
                  "Anti-GP2 IgA as peribiliary-gland niche destruction",
                  "Anti-GP2 IgA may disarm an antimicrobial defence at the peribiliary gland niche the cancers arise from, making it causal rather than merely prognostic",
                  "GP2 is made in PSC peribiliary glands and present in PSC bile (PMID 38964568); all 20 PSC-associated cholangiocarcinomas involved the peribiliary glands (PMID 30102768); anti-GP2 IgA carries a cholangiocarcinoma odds ratio of 5.0 independent of duration, bilirubin and age (PMID 27406039); GP2 is the receptor for bacterial FimH and anti-GP2 antibodies block that binding (PMID 32304568)",
                  "The FimH work is in intestinal M cells, not bile, and reverse causation is equally plausible: gland destruction releases the antigen",
                  "Test whether PSC patient anti-GP2 IgA blocks FimH-mediated binding in biliary tissue, and whether titre precedes rather than follows gland injury in longitudinal samples",
                  "Anti-GP2 IgA is used as a prognostic marker; the causal reading is not published"
                ],
                [
                  "N4",
                  "Smoking protection is not nicotine; AhR ligand",
                  "The protective agent in smoking is likely a combustion product acting through AhR, not nicotine",
                  "Current smokers OR 0.31, former 0.52, effect holds in PSC without IBD (PMID 29881604); snus users who never smoked got no protection from ulcerative colitis (PMID 8144292); the microbial AhR ligand indole-3-carboxaldehyde protects in murine sclerosing cholangitis (PMID 34209524)",
                  "TCDD, the purest AhR agonist, made bile-duct-ligation injury worse (PMID 21095216). The rescue, that persistent ligands harm where rapidly metabolised ones protect, is inference here. Nicotine has been tried three times in PSC but across only 23 patients in total, so those trials are uninformative",
                  "Measure circulating AhR-agonist activity in a PSC biobank with recorded smoking status. Dead if it is not lower in PSC and does not track smoking",
                  "Indigo naturalis is an oral AhR agonist with randomized efficacy in UC; never tried in PSC"
                ],
                [
                  "N5",
                  "NK1R antagonism with aprepitant",
                  "Blocking substance P signalling reduces biliary fibrosis; an approved oral drug exists",
                  "Target reported raised in human PSC tissue, knockout and antagonist both reduced fibrosis in mice (PMID 28256736, not retracted but from the Alpini/Glaser lineage below)",
                  "An independent lab got the opposite sign, with substance P reducing ductular reaction and collagen (PMID 33440226), and PSC recurs in roughly half of transplanted, surgically denervated livers, capping what any neural mechanism can explain",
                  "Replicate the mouse work blind at two independent sites before any protocol is written",
                  "Zero aprepitant trials in PSC or any cholestatic disease"
                ],
                [
                  "N6",
                  "ZIP8 A391T, manganese and oral GlcNAc",
                  "Nearly dropped. A manganese-transport variant linked to Crohn disease might act in PSC, with dietary GlcNAc as the rescue",
                  "The variant lowers manganese and raises Crohn risk; dietary GlcNAc rescued the glycan defect and bile acid dyshomeostasis in those mice",
                  "No PSC association for rs13107325 was found in either the GWAS Catalog or Open Targets, and the allele trends toward lower GGT, the wrong direction for cholestasis",
                  "Look the variant up in the IPSCSG summary statistics. No signal, no candidate",
                  "Metal chelation in PSC is already settled negative (penicillamine RCT, PMID 3410217)"
                ]
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Demoted on prior-art grounds: the hyaluronan/CD44/YAP stiffness loop is already in the clinic as NCT05295680, oral hymecromone in PSC, recruiting with primary completion May 2027, so it is prior art rather than a candidate. Portal-tract lymphatics returned no candidate: in the Mdr2-null model the hepatic lymphatic network is already expanded and hepatic lymphangiogenesis looks protective (https://pubmed.ncbi.nlm.nih.gov/36831193/ , https://pubmed.ncbi.nlm.nih.gov/37673329/ ), so stimulating PROX1/VEGFR3 has no headroom and blocking it points the wrong way." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Earlier-sweep candidates kept below N1-N5 with their stated weaknesses: TMEM16A/ANO1 potentiation as the CFTR-independent apical anion channel (CF-modulator biliary failure and an ANO1 cancer hazard), mesothelin on portal fibroblasts as a compartment-specific antifibrotic target (wrong-sex and wrong-tumour objections), and mosaic loss of chromosome Y (age mismatch and a null IPF precedent)." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Pipeline gap: the active PSC interventional pipeline of roughly 28 studies covers bile acid therapies, microbiome, PPAR agonists, statins, hymecromone, siplizumab, upadacitinib and stents. Nothing targets anion secretion beyond UDCA, senescence, portal fibroblasts, sex chromosomes, or oxygen delivery and the peribiliary plexus." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Dead ends, overreads and retractions", id: "dead", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "danger", lead: "Negative results kept visible on purpose", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "A candidate this programme killed, and a citation it found unsupported, are worth as much as a live hypothesis. They are listed here rather than deleted, so the same ground is not walked twice." }) }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Rows,
            {
              rows: [
                {
                  title: "Cilium loss / HDAC6 as the upstream PSC lesion: dead",
                  detail: "This page previously carried deciliation of cholangiocytes, with HDAC6-dependent ciliophagy as the mechanism, as a candidate. The missing premise has now been tested and went against it: a 2019 Hepatology study found primary cilia absent in PSC-associated cholangiocarcinoma but present in the bile ducts and peribiliary glands of PSC patients and controls alike (https://pubmed.ncbi.nlm.nih.gov/30102768/). Ducts do not lose their cilia in PSC, so deciliation cannot be the upstream lesion. The narrower residual claim is that cilia are lost at the point of malignant transformation, which makes ciliary status a possible dysplasia marker rather than a disease mechanism.",
                  status: { label: "Killed by its own kill test", tone: "danger" }
                },
                {
                  title: "Senolytics in PSC: the preclinical foundation is weak",
                  detail: "PMID 33870156, the paper usually cited for senescent-cell clearance in cholangiopathy, reports every headline effect size at p>0.05 in its own abstract. Senolytics should not be promoted as a PSC candidate on the strength of it.",
                  status: { label: "Overread citation", tone: "warning" }
                },
                {
                  title: "The Fut2 knockout mouse is not a PSC model",
                  detail: "PMID 28056490 is cited as a PSC risk gene causing liver disease, but reports normal liver tests, normal bile flow and normal bile salt secretion; the authors' own conclusion is that the pathology comes from portosystemic shunting with fibrosis they call secondary and mild. It is a vascular malformation, not a cholangiopathy, which incidentally points FUT2 toward N1's territory rather than N2's.",
                  status: { label: "Overread citation", tone: "warning" }
                },
                {
                  title: "Neuroendocrine control of cholangiocytes: a retraction cluster",
                  detail: "At least seven papers from one group (Alpini/Glaser) on neurotransmitter and neuropeptide control of cholangiocytes are retracted, covering serotonin, alpha-1-adrenergic signalling, GABA, H1/H2 histamine in Mdr2-null mice, CGRP, and taurocholate after denervation. Several retractions landed in 2025 and 2026, so reviews written earlier cite them as live findings. The vagotomy and cholinergic-cholangiocyte work underpinning the alpha-7 nicotinic receptor idea comes from the same lab and appears unreplicated. Treat any unreplicated finding from that group as unsupported, including the 2017 NK1R paper behind N5, which is not itself retracted but shares the lineage.",
                  status: { label: "Treat as unsupported until replicated", tone: "danger" }
                },
                {
                  title: "Copper and metal chelation in PSC: settled negative",
                  detail: "A penicillamine randomized controlled trial (PMID 3410217) lowered hepatic copper in 70 patients with zero clinical benefit. Metal-chelation stories in PSC should not be revived without a new mechanism, which is part of why N6 above is nearly dropped.",
                  status: { label: "Closed", tone: "danger" }
                }
              ]
            }
          )
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Seladelpar and the PSC pipeline", id: "seladelpar", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Properties,
            {
              items: [
                { label: "What happened", value: "CymaBay, not Gilead, halted its seladelpar programme in November 2019 over atypical histology seen in a NASH study; the placebo rate for those findings was high at 25%" },
                { label: "Adjudication", value: "The Watkins hepatotoxicity panel concluded the findings do not support injury related to seladelpar" },
                { label: "Regulatory outcome", value: "FDA lifted the holds in 2020; Livdelzi (seladelpar) was approved for primary biliary cholangitis on 14 August 2024" },
                { label: "PSC trial status", value: "NCT04024813 remains the only seladelpar trial in PSC, terminated at n=1, with no replacement study" },
                { label: "Adjacent study", value: "NCT07305363, seladelpar in post-transplant ischemic cholangiopathy, not yet recruiting. Relevant to N1, since that is the comparator condition its argument rests on" }
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Primary sources: the CymaBay proxy filing at https://www.sec.gov/Archives/edgar/data/1042074/000119312520139262/d884785ddefa14a.htm and the FDA approval letter at https://www.accessdata.fda.gov/drugsatfda_docs/nda/2024/217899Orig1s000Approv.pdf" })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Learning layer: how to read this page", id: "learning", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Every example below is a number that appears somewhere else on this page. Read this once and the tables above stop being a wall of digits." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Steps,
            {
              steps: [
                {
                  title: "An odds ratio is a multiplier on the odds, and 1.2 is small",
                  detail: "CARD9 rs4077515-T carries OR 1.21 (1.07-1.37). That means carriers have about 21% higher odds of PSC, which is typical of a non-HLA common variant and is useless for predicting any individual. Now look at HLA-B*08:01 at OR 4.3 (3.0-6.0) and HLA-DRB1*13:01-DQB1*06:03 at OR 4.9 (3.1-7.9). Those are enormous for common variants, and they are why this page says the MHC dominates PSC by orders of magnitude. Most diseases have no common variant anywhere near 4; PSC does, which is a real clue about its biology and not a statistical artefact."
                },
                {
                  title: "Genome-wide significance is 5e-8, and nothing weaker counts",
                  detail: "A GWAS tests roughly a million independent positions, so the usual 0.05 threshold would throw up about 50,000 false hits. Dividing by a million gives 5e-8. This threshold is why the FUT2 entry on this page was corrected: every published PSC figure for FUT2 sits around p 1e-6 to 3e-6 (rs681343-T, OR 1.11, p=3e-6 in the GWAS Catalog; Folseraas 2012 at P=2.1e-6), which looks impressive but is roughly fifty times short of the bar. CARD9 at P=2.18e-3 is further still, about five orders of magnitude short. A p-value near the threshold is a hypothesis awaiting a bigger cohort, not a finding."
                },
                {
                  title: "A p-value measures confidence, not effect size",
                  detail: "These are different questions and conflating them is how weak results get oversold. CARD9's OR of 1.21 is the size of the effect; its p of 2.18e-3 is how sure the study is that the effect is not zero. A large effect measured in a small cohort and a tiny effect measured in a huge one can produce the same p-value."
                },
                {
                  title: "Linkage disequilibrium is why an association cannot name a gene",
                  detail: "Nearby variants are inherited together in blocks, so when one variant inside a block is causal, the whole neighbourhood lights up and its members become statistically near-indistinguishable. GPBAR1 is the textbook case on this page: seven proxies at r-squared = 1.0 (rs3731859, rs13003334, rs10932766, rs736730, rs736731, rs12999734, rs6736362) span a 65 kb block at chr2:218,250,385-218,314,933 covering ARPC2, GPBAR1, AAMP, TMBIM1 and PNKD. TGR5 is the biologically attractive candidate, and the statistics cannot distinguish it from four neighbours. Perfect LD means the data literally contain no information to separate them."
                },
                {
                  title: "A locus is not a gene",
                  detail: "A locus is a stretch of chromosome containing an associated variant, and the gene name attached to it is usually just the nearest or most interesting neighbour. The 9q34 CARD9 block runs about 120 kb and also carries GPSM1, SNAPC4, SDCCAG3, PMPCA, INPP5E and KIAA0310. Calling it the CARD9 locus is a convenience. This is the single most common misreading of any GWAS table, including the one on this page."
                },
                {
                  title: "An eQTL links a variant to how much a gene is transcribed",
                  detail: "An expression quantitative trait locus is a variant whose genotype correlates with a gene's expression level in a given tissue, and it is the usual bridge from a non-coding hit to a gene. rs4077515 is a very strong cis-eQTL for CARD9 at p=5.81e-125, far stronger than its disease association, which is a useful reminder that the two statistics answer different questions. Note the tissue dependence: an eQTL in whole blood may say nothing about cholangiocytes."
                },
                {
                  title: "Direction of effect decides the intervention, so it is not a detail",
                  detail: "An eQTL alone is not enough; you need the sign. At UBASH3A this page carries an unresolved conflict: Goode 2024 reports the protective allele raising UBASH3A, while a 2025 review describes the splicing effect as lowering expression. Those point at opposite interventions, CRISPRa versus CRISPRi. Getting the sign backwards would mean building the exactly wrong tool."
                },
                {
                  title: "Transcript is not protein",
                  detail: "The UBASH3A conflict may not be a contradiction at all. The protective C allele is associated with retention of introns 10 and 11, and intron retention can raise the measured total transcript while lowering functional protein, because a retained intron can introduce a premature stop or send the message down a degradation pathway. RT-qPCR would then read high and a western blot low, both correctly. This is why the readout protocol on this page insists on measuring protein and not only mRNA."
                },
                {
                  title: "Fine-mapping and colocalisation break the LD tie",
                  detail: "Fine-mapping uses the association statistics across a block to compute, for each variant, a posterior probability of being the causal one; colocalisation asks whether a disease signal and an eQTL signal are driven by the same variant rather than two neighbours. The Goode 2024 T-cell work is the example on this page: it puts rs4817988 at 58% posterior probability and rs2836883, the variant this page previously carried, at only 5%. A 58% credible-set leader is real progress and still not certainty, which is the honest way to read any fine-mapping number."
                },
                {
                  title: "MTAG borrows power from other diseases, so its hits are weaker evidence",
                  detail: "Multi-trait analysis of GWAS jointly analyses related diseases, which boosts power but means a hit can be driven largely by the other trait. NKX2-3 reaches genome-wide significance only in MTAG with IBD (OR 0.94, p=1.33e-8); in PSC alone it sits at OR 0.88, p=1.28e-5, and replicated at p=1.2e-3 only. It is best read as an IBD locus bleeding through rather than an independent PSC locus, which is exactly how the target table labels it."
                },
                {
                  title: "Effect size is not tractability",
                  detail: "The two largest effects on this page, the HLA class I and class II haplotypes at OR 4.3 and 4.9, are the least editable things on it: haplotype-wide LD, essential immune genes, and in the class II case an unknown causal peptide, so there is no defined edit to make. Meanwhile UBASH3A has a modest effect and a clear, named, mechanistically specific variant. A workbench should rank by what can be done, not by what is biggest, and the tractability column here is this page's judgement, not a published score."
                },
                {
                  title: "A polygenic disease is not fixed by correcting one common variant",
                  detail: "PSC has roughly 19-23 non-HLA loci of modest effect (OR about 1.15-1.44) on top of a dominant MHC contribution. Removing one OR-1.2 variant shifts population risk by a fraction of a percentage point, as the widget below makes concrete. The point of editing one locus is to test a mechanism in a dish, not to cure a person. Treat every design on this page as a hypothesis-testing instrument."
                }
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Odds ratio to absolute risk", id: "absrisk", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "PSC is rare, and that changes what an odds ratio means in practice. Point prevalence was 16.2 per 100,000 adults in a Swedish population of about 1.5 million (men 23.7, women 8.9) in Lindkvist 2010, https://europepmc.org/article/MED/20683956 , and 6.0 per 100,000 in a Dutch population-based study covering half the Netherlands, https://europepmc.org/article/MED/23775876 . The default below is the Swedish figure, 0.016%." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Grid, { columns: 2, children: [
              /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Input, { label: "Odds ratio", value: orInput, onChange: setOrInput, type: "number" }),
              /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Input, { label: "Baseline prevalence (%)", value: baseline, onChange: setBaseline, type: "number" })
            ] }),
            absRisk ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Metrics,
              {
                metrics: [
                  { value: absRisk.base100k.toFixed(1) + " per 100k", label: "Baseline risk" },
                  { value: absRisk.per100k.toFixed(1) + " per 100k", label: "Risk with this odds ratio" },
                  { value: (absRisk.delta >= 0 ? "+" : "") + (absRisk.delta * 1e3).toFixed(1) + " per 100k", label: "Absolute change", tone: absRisk.delta >= 0 ? "danger" : "success" },
                  { value: absRisk.p1.toFixed(4) + "%", label: "Absolute risk, as a percentage" }
                ]
              }
            ) : null,
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Try the real numbers. CARD9 at 1.21 moves 16.2 per 100,000 to about 19.6, an absolute increase of roughly 3 cases per 100,000 people. The HLA class II haplotype at 4.9 moves it to about 79 per 100,000, which is a fivefold relative jump and still under one in a thousand. Now set the baseline to 30% and re-enter 1.21: the same odds ratio that was worth three cases per 100,000 in PSC is worth about four percentage points in a common disease. The lesson is that an odds ratio is a statement about relative odds and says nothing about absolute burden until you supply the baseline." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "The arithmetic: odds equals p divided by one minus p; multiply the odds by the odds ratio; convert back with p equals odds divided by one plus odds. For small p an odds ratio and a risk ratio are nearly identical, which is why the per-100,000 figures above scale almost linearly with the odds ratio at PSC prevalence." })
          ] })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Open questions", id: "open", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "These gaps are genuine absences in the literature or the databases, not gaps in this page's research. They should stay visible rather than be papered over." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            NumberedList,
            {
              items: [
                "No genome-wide significant FUT2 odds ratio for PSC exists. Every published figure sits at p around 1e-6 in cohorts of up to about 1,900 cases. Either the effect is real and small and needs a larger cohort, or the signal is an IBD spillover. The secretor-status and biliary microbiome finding is the solid part of the FUT2 story.",
                "The causal gene at GPBAR1 is unresolved. Perfect LD proxies (r2 = 1.0: rs3731859, rs13003334, rs10932766, rs736730, rs736731, rs12999734, rs6736362) span ARPC2, GPBAR1, AAMP, TMBIM1 and PNKD, and no published fine-mapping addresses this locus, including the 2024 effort above. The biological case for TGR5 is strong and the statistical case for it specifically is absent.",
                "Open Targets has no PSC entity in its current release: queries for EFO_0004268 and MONDO_0013433 return null and its disease search returns only the parent term sclerosing cholangitis. Evidence on this page therefore comes from the GWAS Catalog, Europe PMC and Ensembl REST rather than Open Targets.",
                "Hypoxia has never been measured in human PSC duct epithelium or peribiliary glands, and has never been correlated with capillary-to-basement-membrane distance in stricture versus non-stricture segments. A literature check closed this question as untested rather than negative: no HIF-1-alpha, CA-IX, GLUT1 or pimonidazole staining of PSC cholangiocytes or peribiliary glands exists, the one near-miss (PMID 22271822) found nuclear HIF-1-alpha only in macrophages, hepatocytes and myofibroblasts in three PSC livers with no duct staining reported, and the transplant paper that ran the assay (PMID 34543480) excluded PSC patients. The periductal vessel histology that candidate N1 rests on dates from 1994 and 1997 and describes interlobular and large ducts, not the hilar ducts where strictures form. This is an absence in the literature, and it is the single premise that decides whether N1 survives.",
                "Whether PSC patient anti-GP2 IgA actually blocks FimH binding in bile, as opposed to intestinal M cells, is untested, so candidate N3 cannot yet be read as causal rather than prognostic."
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Also unresolved at the tooling level: the GWAS Catalog legacy REST API has been retired. Working routes are https://www.ebi.ac.uk/gwas/api/search for lookups and https://www.ebi.ac.uk/gwas/api/v2/studies/GCST004030/associations for study-level effect sizes." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Next experiments", id: "next", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
          Steps,
          {
            steps: [
              {
                title: "Install the UBASH3A protective allele in primary human T cells",
                detail: "rs1893592 is a splice-donor-region variant with the clearest mechanism in the non-HLA set. Note the correction in the design workup below: the risk-to-protective change is A-to-C, a transversion, so base editors cannot write it and prime editing is required. Electroporate RNP into donor CD4 T cells, quantify with CRISPResso2, and read out intron 10/11 retention and TCR-stimulation responses. Falsifiable: if the edit does not change UBASH3A expression or shift TCR signalling, the splice-QTL model fails."
              },
              {
                title: "Correct FUT2 W143X in biliary organoids",
                detail: "rs601338 truncates FUT2 and removes alpha-1,2-fucosylated glycans from bile duct epithelium. Use a cytosine or adenine base editor (design in CRISPOR, outcome check in CRISPResso2) in secretor-negative donor cholangiocyte organoids, then stain with Ulex europaeus agglutinin-I. Falsifiable: restored lectin staining or not."
              },
              {
                title: "CRISPRi tiling of the BACH2 and IL2RA enhancer blocks",
                detail: "Most PSC loci are regulatory with no demarcated causal element. Tile dCas9-KRAB guides across each LD block in primary T cells, analyse with MAGeCK and correct with CRISPRcleanR, and ask which element moves Treg marker expression. Falsifiable: a single element reproduces the eQTL direction, or no element does."
              },
              {
                title: "Raise TGR5 in cholangiocyte organoids with CRISPRa",
                detail: "Biliary TGR5 is reduced in PSC livers, so test whether restoring it protects. Use dCas9-VPR at the GPBAR1 promoter in human ductal organoids, deliver with AAV-DJ given its 64.6% human organoid transduction, and challenge with hydrophobic bile acids. Falsifiable: TGR5 upregulation rescues barrier function and cAMP signalling under bile acid stress, or it does not."
              },
              {
                title: "Model the MST1 missense allele in hepatocytes",
                detail: "MST1 carries PSC's strongest non-HLA common signal and is liver-secreted, which makes it the one target where an in vivo delivery route already works. Base-edit rs3197999 into primary human hepatocytes or iPSC-derived hepatocytes, measure MSP secretion and RON pathway activation in co-cultured macrophages. Falsifiable: the risk allele changes MSP output, or the eQTL is driven by a neighbouring gene in the 89-gene LD block."
              },
              {
                title: "Stain archived PSC explants for hypoxia and capillary displacement",
                detail: "The cheapest decisive experiment on this page, and the one that closes candidate N1's missing premise. Archived explant tissue needs no new consent. CD31 or CD34 with collagen IV to measure capillary-to-basement-membrane distance, against HIF-1-alpha, CA-IX and GLUT1 in both epithelium and peribiliary glands, comparing stricture and non-stricture segments from the same explant, with post-transplant ischemic strictures as a positive control. Falsifiable: hypoxia scores are elevated in stricture segments and track diffusion distance, or they are not and N1 is dead."
              },
              {
                title: "Reanalyse the bile sialidase cohort for a FUT2 interaction",
                detail: "Candidate N2's first test costs nothing beyond genotyping stored DNA. Call rs601338 in the cohort behind the bile sialidase preprint and fit event-free survival against sialidase abundance, secretor genotype and their interaction term. Falsifiable: a null interaction term kills the gene-microbe reading, leaving only the main effects both literatures already report."
              },
              {
                title: "Re-derive the target table from primary data",
                detail: "Before building on any number here, pull the PSC associations from the GWAS Catalog v2 study-association endpoint and check every lead variant's frequency and constraint in gnomAD. Open Targets is not usable for this: it has no PSC disease entity in its current release. Treat disagreement with this table as the table being wrong."
              }
            ]
          }
        ) }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Divider, {}),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Sources", id: "sources", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
          LinkCards,
          {
            numbered: true,
            links: [
              { title: "Dense genotyping identifies nine new PSC risk loci", site: "Nature Genetics (Liu et al. 2013)", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC3667736/" },
              { title: "GWAS of PSC: new risk loci and the genetic relationship with IBD", site: "Nature Genetics (Ji et al. 2017)", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC5540332/" },
              { title: "GWAS in PSC identifies two non-HLA susceptibility loci", site: "Nature Genetics (Melum et al. 2011)", href: "https://www.nature.com/articles/ng.728" },
              { title: "Extended GWAS analysis in PSC detects multiple novel risk loci (FUT2)", site: "Journal of Hepatology (Folseraas et al. 2012)", href: "https://pubmed.ncbi.nlm.nih.gov/22521342/" },
              { title: "Refinement of the MHC risk map in a Scandinavian PSC population", site: "PLOS One (Hov et al. 2014)", href: "https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0114486" },
              { title: "Mutational characterization of the bile acid receptor TGR5 in PSC", site: "PLOS One (Hov et al. 2010)", href: "https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0012403" },
              { title: "Downregulation of TGR5 in biliary epithelial cells in sclerosing cholangitis", site: "Journal of Hepatology", href: "https://www.journal-of-hepatology.eu/article/S0168-8278(21)00244-0/fulltext" },
              { title: "Three UC susceptibility loci associated with PSC (IL2, REL, CARD9)", site: "Hepatology (Janse et al. 2011)", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC3121050/" },
              { title: "MTAG analysis of PSC with IBD (NKX2-3 and others)", site: "Nature Communications 2023", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC9958016/" },
              { title: "Fine-mapping and molecular characterisation of PSC genetic risk loci", site: "Nature Communications (Goode et al. 2024)", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC11541731/" },
              { title: "Exploring UBASH3A: from immune regulation to autoimmune diseases", site: "Journal of Translational Medicine 2025", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC12291370/" },
              { title: "Loss of protein kinase D2 activity protects against bleomycin-induced dermal fibrosis in mice", site: "Laboratory Investigation 2023", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC10507682/" },
              { title: "Oncogenic role of protein kinase D family kinases in cholangiocarcinoma", site: "Cells 2022", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC9562908/" },
              { title: "UBASH3A gene record, canonical transcript and Pfam domains", site: "Ensembl REST", href: "https://rest.ensembl.org/lookup/symbol/homo_sapiens/UBASH3A?expand=1;content-type=application/json" },
              { title: "PRKD2 gene record, canonical transcript and Pfam domains", site: "Ensembl REST", href: "https://rest.ensembl.org/lookup/symbol/homo_sapiens/PRKD2?expand=1;content-type=application/json" },
              { title: "rs1893592 variant record (GRCh38 chr21:42,434,957)", site: "Ensembl REST", href: "https://rest.ensembl.org/variation/human/rs1893592?content-type=application/json" },
              { title: "rs313839 variant record (GRCh38 chr19:46,718,300)", site: "Ensembl REST", href: "https://rest.ensembl.org/variation/human/rs313839?content-type=application/json" },
              { title: "Genomic sequence used to compute the UBASH3A guide candidates", site: "Ensembl REST sequence endpoint", href: "https://rest.ensembl.org/sequence/region/human/21:42434757..42435157?content-type=application/json" },
              { title: "UBASH3A and PRKD2 expression by tissue", site: "GTEx Portal v8 / Human Protein Atlas", href: "https://gtexportal.org/home/gene/UBASH3A" },
              { title: "Genetic architecture of PSC: shared pathways with IBD and gut-liver axis mediation", site: "International Journal of Surgery 2026", href: "https://europepmc.org/article/MED/41186586" },
              { title: "NK cell and STAT3 axis as a shared immunogenetic hub in PSC and UC", site: "Life 2026", href: "https://europepmc.org/article/MED/42355477" },
              { title: "CD226-NECTIN2 T cell to cholangiocyte interaction in bile duct inflammation", site: "Journal of Hepatology 2026", href: "https://europepmc.org/article/MED/42833310" },
              { title: "Cholangiocyte biology in PSC and other cholangiopathies", site: "Physiological Reviews 2026", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC13148226/" },
              { title: "GWAS Catalog study GCST004030 (Ji 2017) association records", site: "EMBL-EBI GWAS Catalog API", href: "https://www.ebi.ac.uk/gwas/api/v2/studies/GCST004030/associations" },
              { title: "Ensembl REST LD proxies for rs11554825 (1000G phase 3 EUR)", site: "Ensembl REST", href: "https://rest.ensembl.org/ld/human/rs11554825/1000GENOMES:phase_3:EUR?r2=0.8;content-type=application/json" },
              { title: "Management of primary sclerosing cholangitis: current state of the art", site: "Hepatology Communications 2024", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC11567710/" },
              { title: "AASLD practice guidance on PSC and cholangiocarcinoma", site: "Hepatology 2023", href: "https://journals.lww.com/hep/Fulltext/2023/02000/AASLD_practice_guidance_on_primary_sclerosing.29.aspx" },
              { title: "Gene manipulation in liver ductal organoids by optimized AAV vectors", site: "Journal of Biological Chemistry", href: "https://www.jbc.org/article/S0021-9258(20)32093-7/fulltext" },
              { title: "AAV8-mediated genetic labeling of cholangiocytes in neonatal murine liver", site: "Pharmaceutics 2020", href: "https://www.mdpi.com/1999-4923/12/4/351" },
              { title: "Liver-specific in vivo base editing of Angptl3 via AAV delivery", site: "PMC", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC10273718/" },
              { title: "Primary cilia in PSC bile ducts and PSC-associated cholangiocarcinoma", site: "Hepatology 2019 (PMID 30102768)", href: "https://pubmed.ncbi.nlm.nih.gov/30102768/" },
              { title: "Periductal capillaries preserved but displaced by concentric fibrosis in PSC", site: "PMID 9224746", href: "https://pubmed.ncbi.nlm.nih.gov/9224746/" },
              { title: "Microvascular density, hypoxia and peribiliary gland maturation in transplant ischemic strictures", site: "PMID 34543480", href: "https://pubmed.ncbi.nlm.nih.gov/34543480/" },
              { title: "Peribiliary gland hyperplasia tracks fibrosis in large PSC ducts", site: "PMID 26119688", href: "https://pubmed.ncbi.nlm.nih.gov/26119688/" },
              { title: "Hypoxia with TGF-beta drives cholangiocyte EMT in biliary strictures", site: "PMID 42234402", href: "https://pubmed.ncbi.nlm.nih.gov/42234402/" },
              { title: "Nuclear HIF-1-alpha in PSC liver: macrophages, hepatocytes and myofibroblasts, no duct staining reported", site: "PMID 22271822", href: "https://pubmed.ncbi.nlm.nih.gov/22271822/" },
              { title: "FUT2 non-secretor status, cholangitis episodes and dominant stenosis in PSC", site: "PMID 24612312", href: "https://pubmed.ncbi.nlm.nih.gov/24612312/" },
              { title: "Bacterial sialidase in PSC bile and event-free survival (preprint, not peer reviewed)", site: "medRxiv 2024", href: "https://doi.org/10.1101/2024.06.27.24309484" },
              { title: "Sialylated and alpha-1,2-fucosylated glycans on biliary epithelium", site: "PMID 26045275", href: "https://pubmed.ncbi.nlm.nih.gov/26045275/" },
              { title: "Fut2 knockout mouse liver phenotype is portosystemic shunting, not cholangiopathy", site: "PMID 28056490", href: "https://pubmed.ncbi.nlm.nih.gov/28056490/" },
              { title: "GP2 expression in PSC peribiliary glands and bile", site: "PMID 38964568", href: "https://pubmed.ncbi.nlm.nih.gov/38964568/" },
              { title: "Anti-GP2 IgA and cholangiocarcinoma risk in PSC", site: "PMID 27406039", href: "https://pubmed.ncbi.nlm.nih.gov/27406039/" },
              { title: "GP2 as the FimH receptor and antibody blockade of binding", site: "PMID 32304568", href: "https://pubmed.ncbi.nlm.nih.gov/32304568/" },
              { title: "Smoking and PSC risk, including patients without IBD", site: "PMID 29881604", href: "https://pubmed.ncbi.nlm.nih.gov/29881604/" },
              { title: "Snus use and ulcerative colitis: no protection without combustion", site: "PMID 8144292", href: "https://pubmed.ncbi.nlm.nih.gov/8144292/" },
              { title: "Indole-3-carboxaldehyde, an AhR ligand, protects in murine sclerosing cholangitis", site: "PMID 34209524", href: "https://pubmed.ncbi.nlm.nih.gov/34209524/" },
              { title: "TCDD worsens bile-duct-ligation injury", site: "PMID 21095216", href: "https://pubmed.ncbi.nlm.nih.gov/21095216/" },
              { title: "Substance P reduces ductular reaction and collagen: independent lab, opposite sign", site: "PMID 33440226", href: "https://pubmed.ncbi.nlm.nih.gov/33440226/" },
              { title: "Senescent-cell clearance in cholangiopathy: headline effects at p>0.05", site: "PMID 33870156", href: "https://pubmed.ncbi.nlm.nih.gov/33870156/" },
              { title: "Penicillamine in PSC: hepatic copper lowered, no clinical benefit", site: "PMID 3410217", href: "https://pubmed.ncbi.nlm.nih.gov/3410217/" },
              { title: "Hepatic lymphatic network expanded in Mdr2-null mice", site: "PMID 36831193", href: "https://pubmed.ncbi.nlm.nih.gov/36831193/" },
              { title: "Hepatic lymphangiogenesis appears protective in cholestatic injury", site: "PMID 37673329", href: "https://pubmed.ncbi.nlm.nih.gov/37673329/" },
              { title: "Oral hymecromone in PSC (prior art for the HA/CD44/YAP loop)", site: "ClinicalTrials.gov NCT05295680", href: "https://clinicaltrials.gov/study/NCT05295680" },
              { title: "CymaBay proxy filing covering the 2019 seladelpar NASH histology hold", site: "SEC EDGAR", href: "https://www.sec.gov/Archives/edgar/data/1042074/000119312520139262/d884785ddefa14a.htm" },
              { title: "Seladelpar (Livdelzi) approval letter for primary biliary cholangitis, 14 August 2024", site: "FDA", href: "https://www.accessdata.fda.gov/drugsatfda_docs/nda/2024/217899Orig1s000Approv.pdf" }
            ]
          }
        ) })
      ]
    }
  );
}
/*! Bundled license information:

react/cjs/react.production.min.js:
  (**
   * @license React
   * react.production.min.js
   *
   * Copyright (c) Facebook, Inc. and its affiliates.
   *
   * This source code is licensed under the MIT license found in the
   * LICENSE file in the root directory of this source tree.
   *)

react/cjs/react-jsx-runtime.production.min.js:
  (**
   * @license React
   * react-jsx-runtime.production.min.js
   *
   * Copyright (c) Facebook, Inc. and its affiliates.
   *
   * This source code is licensed under the MIT license found in the
   * LICENSE file in the root directory of this source tree.
   *)
*/
