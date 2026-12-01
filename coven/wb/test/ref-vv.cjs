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
function Toggle(p) {
  return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", { className: "wb-toggle", children: [
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", { type: "checkbox", checked: p.value, disabled: p.disabled, onChange: (e) => p.onChange(e.target.checked) }),
    /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: p.label })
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

// src/vv.canvas.tsx
var import_jsx_runtime2 = __toESM(require_jsx_runtime());
var FUKAYA = [
  { gene: "CASZ1", snp: "rs11121615", beta: 0.263, dir: "decrease", ci: "0.23-0.29", p: "4e-65", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "PIEZO1", snp: "rs2911463", beta: 0.174, dir: "decrease", ci: "0.14-0.21", p: "5e-29", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "PPP3R1-AS1", snp: "rs2861819", beta: 0.159, dir: "increase", ci: "0.13-0.19", p: "1e-23", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "STIM2 / TBC1D19", snp: "rs28558138", beta: 0.135, dir: "decrease", ci: "0.11-0.16", p: "5e-19", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "PIEZO1 (2nd signal)", snp: "rs8053350", beta: 0.132, dir: "decrease", ci: "0.10-0.16", p: "7e-19", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "SLC12A2", snp: "rs3101725", beta: 0.143, dir: "decrease", ci: "0.11-0.18", p: "9e-18", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "EBF1", snp: "rs11135046", beta: 0.12, dir: "decrease", ci: "0.091-0.149", p: "3e-16", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "NFATC2", snp: "rs12625547", beta: 0.147, dir: "decrease", ci: "0.11-0.19", p: "7e-13", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "H3C8 / H2BC9 (histone cluster)", snp: "rs7773004", beta: 0.113, dir: "decrease", ci: "0.084-0.142", p: "2e-14", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "KCNJ2", snp: "rs236597", beta: 0.117, dir: "decrease", ci: "0.084-0.15", p: "2e-12", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "GATA2-AS1", snp: "rs7614922", beta: 0.14, dir: "increase", ci: "0.10-0.18", p: "4e-12", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "HDAC7", snp: "rs73107980", beta: 0.11, dir: "increase", ci: "0.077-0.143", p: "8e-11", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "SOX18", snp: "rs816943", beta: 0.094, dir: "decrease", ci: "0.065-0.123", p: "2e-10", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "AGGF1 / CRHBP", snp: "rs247749", beta: 0.099, dir: "increase", ci: "0.066-0.132", p: "9e-9", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "FUT2 / MAMSTR", snp: "rs584768", beta: 0.084, dir: "increase", ci: "0.055-0.113", p: "1e-8", source: "GCST007225", study: "Fukaya 2018" },
  { gene: "LBH", snp: "rs2089657", beta: 0.104, dir: "decrease", ci: "0.067-0.141", p: "2e-8", source: "GCST007225", study: "Fukaya 2018" }
];
var FINN = [
  { gene: "CASZ1", snp: "rs11121615", beta: 0.2388, dir: "decrease", ci: "0.21-0.27", p: "8e-67", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "PIEZO1", snp: "rs2932690", beta: 0.1825, dir: "decrease", ci: "0.16-0.21", p: "1e-39", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "STIM2 / TBC1D19", snp: "rs28558138", beta: 0.1216, dir: "decrease", ci: "0.095-0.148", p: "6e-19", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "EBF1", snp: "rs1432679", beta: 0.12, dir: "decrease", ci: "0.093-0.147", p: "1e-18", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "HDAC7", snp: "rs11168245", beta: 0.1323, dir: "increase", ci: "0.10-0.16", p: "1e-17", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "NFATC2", snp: "rs12625547", beta: 0.1499, dir: "decrease", ci: "0.11-0.19", p: "1e-16", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "PPP3R1", snp: "rs4296409", beta: 0.1182, dir: "increase", ci: "0.09-0.147", p: "6e-16", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "SLC12A2-DT", snp: "rs2250127", beta: 0.1511, dir: "increase", ci: "0.11-0.19", p: "2e-16", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "GJD3 / GJD3-AS1", snp: "rs201955556", beta: 0.4732, dir: "decrease", ci: "0.35-0.59", p: "1e-14", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "GATA2-AS1 / LINC01565", snp: "rs9861608", beta: 0.1926, dir: "increase", ci: "0.13-0.25", p: "6e-11", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "TGFBR3", snp: "rs6662887", beta: 0.0866, dir: "decrease", ci: "0.058-0.115", p: "4e-9", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "TGFB2", snp: "rs192335285", beta: 0.7744, dir: "increase", ci: "0.50-1.05", p: "2e-8", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "KLF2 / EPS15L1", snp: "rs10421742", beta: 0.092, dir: "decrease", ci: "0.059-0.125", p: "3e-8", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "ARHGAP6 (X)", snp: "rs5979390", beta: 0.0788, dir: "decrease", ci: "0.053-0.105", p: "2e-9", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "SRPX (X)", snp: "rs35318931", beta: 0.1524, dir: "decrease", ci: "0.10-0.20", p: "1e-9", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "ABO", snp: "rs635634", beta: 0.0997, dir: "decrease", ci: "0.067-0.132", p: "3e-9", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "FBLN7", snp: "rs2872109", beta: 0.0969, dir: "decrease", ci: "0.067-0.126", p: "1e-10", source: "GCST90246234", study: "FinnGen 2023" },
  { gene: "ITGA6", snp: "rs56011402", beta: 0.094, dir: "increase", ci: "0.063-0.125", p: "3e-9", source: "GCST90246234", study: "FinnGen 2023" }
];
var PAMS = {
  ngg: { label: "SpCas9 NGG", re: /[ACGT]GG/, len: 20, pamLen: 3, threePrime: true },
  ng: { label: "SpCas9-NG", re: /[ACGT]G/, len: 20, pamLen: 2, threePrime: true },
  nngrrt: { label: "SaCas9 NNGRRT", re: /[ACGT][ACGT]G[AG][AG]T/, len: 21, pamLen: 6, threePrime: true },
  tttv: { label: "Cas12a TTTV", re: /TTT[ACG]/, len: 23, pamLen: 4, threePrime: false },
  // SpRY near-PAMless SpCas9 variant; relaxed NRN (>NYN) PAM. Walton et al., Science 2020 (PMID 32217751).
  nrn: { label: "SpRY NRN (near-PAMless)", re: /[ACGT][AG][ACGT]/, len: 20, pamLen: 3, threePrime: true }
};
function rc(s) {
  const m = { A: "T", C: "G", G: "C", T: "A", N: "N" };
  return s.split("").reverse().map((c) => m[c] || "N").join("");
}
function gc(s) {
  const n = s.split("").filter((c) => c === "G" || c === "C").length;
  return s.length ? 100 * n / s.length : 0;
}
function heuristic(spacer) {
  const g = gc(spacer);
  let s = 100 - Math.abs(g - 50) * 1.4;
  if (/TTTT/.test(spacer)) s -= 25;
  if (/(A{5}|C{5}|G{5}|T{5})/.test(spacer)) s -= 15;
  const last = spacer.slice(-1);
  if (last === "G" || last === "C") s += 5;
  return Math.max(0, Math.min(100, Math.round(s)));
}
function findGuides(seq, key) {
  const cfg = PAMS[key];
  const out = [];
  const scan = (s, strand) => {
    for (let i = 0; i + cfg.pamLen <= s.length; i++) {
      const pam = s.slice(i, i + cfg.pamLen);
      if (!cfg.re.test(pam) || !new RegExp("^" + cfg.re.source + "$").test(pam)) continue;
      let spacer = "";
      let start = 0;
      if (cfg.threePrime) {
        if (i < cfg.len) continue;
        spacer = s.slice(i - cfg.len, i);
        start = i - cfg.len;
      } else {
        if (i + cfg.pamLen + cfg.len > s.length) continue;
        spacer = s.slice(i + cfg.pamLen, i + cfg.pamLen + cfg.len);
        start = i + cfg.pamLen;
      }
      if (/[^ACGT]/.test(spacer)) continue;
      const pos = strand === "+" ? start + 1 : s.length - start - spacer.length + 1;
      out.push({ spacer, pam, pos, strand, gc: Math.round(gc(spacer)), score: heuristic(spacer) });
    }
  };
  scan(seq, "+");
  scan(rc(seq), "-");
  return out.sort((a, b) => b.score - a.score).slice(0, 40);
}
function App() {
  const theme = useGrokTheme();
  const [cohort, setCohort] = (0, import_react2.useState)("fukaya");
  const [sortBy, setSortBy] = (0, import_react2.useState)("effect");
  const [minBeta, setMinBeta] = (0, import_react2.useState)("0");
  const [onlyRisk, setOnlyRisk] = (0, import_react2.useState)(false);
  const rowsData = (0, import_react2.useMemo)(() => {
    const base = cohort === "fukaya" ? FUKAYA : FINN;
    const mb = parseFloat(minBeta) || 0;
    let r = base.filter((x) => x.beta >= mb);
    if (onlyRisk) r = r.filter((x) => x.dir === "increase");
    r = [...r];
    if (sortBy === "effect") r.sort((a, b) => b.beta - a.beta);
    if (sortBy === "gene") r.sort((a, b) => a.gene.localeCompare(b.gene));
    if (sortBy === "pvalue") r.sort((a, b) => parseFloat(a.p.split("e")[1]) - parseFloat(b.p.split("e")[1]));
    return r;
  }, [cohort, sortBy, minBeta, onlyRisk]);
  const [seq, setSeq] = (0, import_react2.useState)("GCTAGCTGACCTGGAGTTCAGGCTGGTCACGTGACCTAGGACCTTGAGCTCAGGTTCCAGACCAGCCTGGGCAACATAGCGAGACCCCGTCTCTACAAAA");
  const [pam, setPam] = (0, import_react2.useState)("ngg");
  const clean = (0, import_react2.useMemo)(() => seq.toUpperCase().replace(/[^ACGTN]/g, ""), [seq]);
  const guides = (0, import_react2.useMemo)(() => findGuides(clean, pam), [clean, pam]);
  const [orInput, setOrInput] = (0, import_react2.useState)("1.2");
  const [baseline, setBaseline] = (0, import_react2.useState)("30");
  const absRisk = (0, import_react2.useMemo)(() => {
    const o = parseFloat(orInput);
    const p0 = parseFloat(baseline) / 100;
    if (!o || !p0 || p0 >= 1) return null;
    const odds0 = p0 / (1 - p0);
    const odds1 = odds0 * o;
    const p1 = odds1 / (1 + odds1);
    return { p1: p1 * 100, delta: (p1 - p0) * 100 };
  }, [orInput, baseline]);
  const mono = { fontFamily: theme.font.mono, fontSize: "12px", color: theme.text.primary };
  return /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(
    Page,
    {
      title: "Varicose veins research workbench",
      summary: "Published genetics of varicose veins and chronic venous insufficiency, with every figure carried back to a source retrieved on 4 Nov 2026, plus a learning layer and a client-side guide-RNA finder. A research tool, not medical advice.",
      width: "wide",
      children: [
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "warning", lead: "Research tool, not medical advice", children: "Nothing here is a treatment, a diagnosis, or a clinical recommendation. No molecular therapy for varicose veins exists. Editing strategies on this page are speculative design exercises against published genetic associations." }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
          TableOfContents,
          {
            items: [
              { label: "Orientation: the disease and the vein" },
              { label: "Risk loci" },
              { label: "Effect sizes", depth: 1 },
              { label: "Variants with real odds ratios", depth: 1 },
              { label: "Named but no retrieved effect size", depth: 1 },
              { label: "How the evidence grew: 30 loci to 139" },
              { label: "Mechanisms" },
              { label: "Novel inference: FOXO1 and venous valve neogenesis" },
              { label: "Evidence chain", depth: 1 },
              { label: "Why it could be wrong", depth: 1 },
              { label: "Staged path, each stage a kill test", depth: 1 },
              { label: "Pharmacology and prior art", depth: 1 },
              { label: "Sources for the FOXO1 inference", depth: 1 },
              { label: "Mendelian randomisation" },
              { label: "Editing strategies and delivery" },
              { label: "Open-source tool catalog" },
              { label: "Guide-RNA finder" },
              { label: "Learning layer: how to read this page" },
              { label: "Odds ratio to absolute risk", depth: 1 },
              { label: "Open questions and what is not verified" },
              { label: "Next experiments" }
            ]
          }
        ),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Orientation: the disease and the vein", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Metrics,
            {
              metrics: [
                { value: "~1/3", label: "Of Western society affected", detail: "Ahmed 2022, Nat Commun" },
                { value: "$14.9B", label: "Annual US cost", detail: "Ahmed 2022" },
                { value: "~17%", label: "Heritability", detail: "Ahmed 2022" },
                { value: "0", label: "Approved medical therapies", detail: "Fukaya 2018, Circulation" }
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Chronic venous disease presents as varicose veins: dilated, tortuous veins with dysfunctional valves and venous reflux, which if untreated progresses to chronic venous insufficiency and venous leg ulcer. That sequence is stated directly in the 2021 Vessel Plus review at https://pmc.ncbi.nlm.nih.gov/articles/PMC8270011/" }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Prevalence estimates vary enormously by geography and by diagnostic criteria. The Beebe-Dimmer 2005 epidemiology review reports chronic venous insufficiency at under 1% to 40% in women and under 1% to 17% in men, and varicose veins at under 1% to 73% in women and 2% to 56% in men, with established risk factors of older age, female sex, pregnancy, family history, obesity and occupations involving standing. Source: https://europepmc.org/article/MED/15723761" }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Disease is staged with CEAP (Clinical, Etiology, Anatomy, Pathophysiology), revised by consensus in 2004 and explicitly a descriptive classification rather than a severity score: https://europepmc.org/article/MED/15622385" }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Properties,
            {
              items: [
                { label: "Vein wall, as described in the literature", value: "Matrix metalloproteinase expression and activity are altered in varicose veins and venous leg ulcer, increasing proteolysis of collagen and elastin in the extracellular matrix and weakening the wall (PMC8270011)." },
                { label: "Smooth muscle and tone", value: "The same review states MMPs can promote venous dilation by increasing release of endothelium-derived vasodilators and activating potassium channels, hyperpolarising and relaxing smooth muscle." },
                { label: "What modulates it", value: "Venous hydrostatic pressure, hypoxia, tissue metabolites and inflammation, per PMC8270011." },
                { label: "Management", value: "Compression stockings, sclerotherapy, surgical removal; venotonics promoted to slow progression; sulodexide reported of benefit in venous leg ulcer and chronic venous insufficiency (PMC8270011). Ahmed 2022 describes management as compression or surgical ablation." }
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "info", lead: "Partly unretrieved", children: "A quantitative account of reflux hemodynamics (ambulatory venous pressure, reflux time thresholds on duplex, the calf muscle pump) was not retrieved from a source I opened. The valve histology and the developmental biology of the venous valve likewise rest on reviews I have titles for but did not read in full. Treat the hemodynamics above as the qualitative statement the reviews make, and nothing more." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Risk loci", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "danger", lead: "These are betas, not odds ratios", children: "The GWAS Catalog stores these two studies as beta coefficients with 95% confidence intervals, not as odds ratios, and the column below is labelled accordingly. A beta here is the change in the study's modelled outcome scale per copy of the effect allele; it is not a multiplier on risk, and converting one to an odds ratio requires knowing the exact model and scale the authors used, which the Catalog association records do not state. Rather than guess, no conversion was done. The direction word (increase or decrease) is the direction of the Catalog's reported effect, not a statement that the allele raises or lowers disease risk." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Grid, { columns: 4, children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Segmented, { options: [{ value: "fukaya", label: "Fukaya 2018 (UKB)" }, { value: "finn", label: "FinnGen 2023" }], value: cohort, onChange: setCohort }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Segmented, { options: [{ value: "effect", label: "Effect" }, { value: "pvalue", label: "P-value" }, { value: "gene", label: "Gene" }], value: sortBy, onChange: setSortBy }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Input, { label: "Minimum |beta|", value: minBeta, onChange: setMinBeta, type: "number" }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Toggle, { label: "Only 'increase' direction", value: onlyRisk, onChange: setOnlyRisk })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Mapped gene", "Lead SNP", "Beta (95% CI)", "Direction", "P", "Source"],
              align: ["start", "start", "end", "start", "end", "start"],
              rows: rowsData.map((r) => [
                r.gene,
                r.snp,
                r.beta.toFixed(3) + " [" + r.ci + "]",
                r.dir,
                r.p,
                r.source
              ])
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Fukaya associations retrieved from https://www.ebi.ac.uk/gwas/api/v2/studies/GCST007225/associations and FinnGen from https://www.ebi.ac.uk/gwas/api/v2/studies/GCST90246234/associations" }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Shadrina 2019 (GCST008057) reports the same lead variants, CASZ1 rs11121615 at p 3e-76, PIEZO1 rs2911463 at p 2e-34 and PPP3R1-AS1 rs2861819 at p 9e-27, but on a linear-model scale with betas around 0.003 to 0.007, so its effect sizes are not comparable with the table above and are not merged into it. Source: https://www.ebi.ac.uk/gwas/api/v2/studies/GCST008057/associations" }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Effect sizes", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Bars,
              {
                bars: rowsData.slice(0, 12).map((r) => ({
                  label: r.gene + " (" + r.snp + ")",
                  value: r.beta,
                  display: r.beta.toFixed(3),
                  meta: r.dir + ", p " + r.p
                }))
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Absolute beta, largest first, for the current filter. CASZ1 dominates both cohorts, and PIEZO1 is second in both." })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Variants with real odds ratios", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Three figures in this literature are reported by their authors as odds ratios, and these are the only ORs on this page that came from a source I retrieved." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Table,
              {
                columns: ["Variant", "Gene", "Odds ratio (95% CI)", "P", "Note", "Source"],
                align: ["start", "start", "end", "end", "start", "start"],
                rows: [
                  ["p.Pro59Thr (missense)", "GJD3", "0.62 (0.55-0.70)", "1.0e-14", "Protective, low-frequency, enriched in Finns; connexin family, proposed drug target", "PMC9849365"],
                  ["rs2836405-G", "near ERG", "1.09 (1.05-1.13)", "3.1e-8", "Female-specific association", "PMC9849365"],
                  ["Height instrument (MR)", "polygenic", "1.26", "2.07e-16", "Inverse-variance weighted MR, not a locus", "PMC6400474"]
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "FinnGen full text: https://pmc.ncbi.nlm.nih.gov/articles/PMC9849365/ and Fukaya full text: https://pmc.ncbi.nlm.nih.gov/articles/PMC6400474/" })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Named but no retrieved effect size", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Gene", "Status", "What was actually retrieved"],
              rows: [
                ["HFE", { text: "No effect size retrieved", tone: "warning" }, "Named only as a prioritised causal gene in the Shadrina 2019 abstract (https://pmc.ncbi.nlm.nih.gov/articles/PMC6490943/). It does not appear in the GWAS Catalog association records I pulled for GCST008057 or GCST007225."],
                ["SOX9", { text: "No effect size retrieved", tone: "warning" }, "Same: named in the Shadrina 2019 abstract only. Note the Catalog does carry SOX18 (rs816943) in Fukaya, which is a different gene."],
                ["MTHFR", { text: "No source retrieved at all", tone: "danger" }, "No retrieved source associates MTHFR with varicose veins at genome-wide significance. It was not in any Catalog association list or abstract I opened. Candidate-gene literature may exist but was not verified here."]
              ]
            }
          ) })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "How the evidence grew: 30 loci to 139", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Study", "Year", "Journal", "Cohort", "Cases", "Loci", "Source"],
              align: ["start", "end", "start", "start", "end", "end", "start"],
              emphasis: 5,
              rows: [
                ["Shadrina (Russian exome chip)", "2018", "Gene", "273 + 447 cases, 250 + 443 controls, ethnic Russians", "720", "0 genome-wide", "PMID 29551506"],
                ["Fukaya", "2018", "Circulation", "UK Biobank; risk model in 493,519, GWAS in 337,536", "9,577", "30", "PMC6400474"],
                ["Shadrina", "2019", "PLoS Genet", "408,455 Europeans (UK Biobank)", "not stated in abstract", "12", "PMC6490943"],
                ["Taiwan cohort", "2022", "Phlebology", "96 patients vs 1,000 Taiwan Biobank controls", "96", "6 SNPs", "PMID 35099328"],
                ["Ahmed", "2022", "Nat Commun", "UK Biobank 401,656 + 23andMe 408,969 = 810,625", "135,514", "49 signals at 46 loci", "PMC9163161"],
                ["FinnGen", "2023", "Commun Biol", "17,027 cases, 190,028 controls, Finland", "17,027", "50 (29 novel)", "PMC9849365"],
                ["Million Veteran Program", "2023", "Nat Cardiovasc Res", "MVP plus four biobanks; 1,334,301 controls", "49,765", "139", "doi 10.1038/s44161-022-00196-5"],
                ["UK Biobank exome", "2024", "PLoS Genet", "UK Biobank whole-exome sequencing", "not stated in abstract", "36 common variants + 3 rare-variant genes", "PMC11233024"]
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "The jump from 30 to 139 loci is almost entirely sample size: Fukaya had 9,577 cases, the Million Veteran Program analysis had 49,765 cases against 1.33 million controls. Cohort figures are quoted from each paper's abstract as retrieved through Europe PMC." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "info", lead: "Not verified", children: "The Million Veteran Program paper is not open access. Its 139-locus count, cohort sizes and pathway claims come from the abstract only; I could not retrieve its locus table, so none of its individual variants appear in the effect-size table above." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Mechanisms", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Mechanosensation, led by PIEZO1", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "PIEZO1 is the strongest mechanistic thread on this page, because it is the one locus where human genetics, mouse developmental biology and rare-variant burden all converge on the same gene." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Rows,
              {
                rows: [
                  { title: "Human loss of function causes lymphatic disease", detail: "Homozygous and compound heterozygous PIEZO1 mutations cause an autosomal recessive generalized lymphatic dysplasia with a high incidence of non-immune hydrops fetalis.", meta: "PMC4568316" },
                  { title: "Independently replicated", detail: "A second 2015 group found impaired PIEZO1 function in a novel autosomal recessive congenital lymphatic dysplasia, and notes that gain-of-function PIEZO1 instead causes dehydrated hereditary stomatocytosis.", meta: "PMC4578306" },
                  { title: "Required for lymphatic valve formation in mice", detail: "Endothelial Piezo1 deletion (Tie2Cre or Lyve1Cre) impairs lymphatic valve formation.", meta: "PMC6294938" },
                  { title: "It is the shear sensor", detail: "Piezo1 senses oscillating shear stress and feeds that signal into the genetic program controlling lymphatic valve development and maintenance.", meta: "PMC6483520" },
                  { title: "Flow-activated lymphatic expansion", detail: "Piezo1 identified as the upstream mechanosensor for an ORAI1-mediated pathway triggering lymphatic sprouting via Notch downregulation.", meta: "PMC9308715" },
                  { title: "Rare-variant burden in varicose veins", detail: "Gene-level collapsing analysis in UK Biobank exomes makes PIEZO1 the strongest gene, p = 5.05e-31, significant in both single-variant and collapsing analyses.", meta: "PMC11233024" },
                  { title: "Common-variant signal", detail: "Two independent common signals in Fukaya (rs2911463 p 5e-29, rs8053350 p 7e-19) and one in FinnGen (rs2932690 p 1e-39).", meta: "GWAS Catalog" }
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "danger", lead: "The gap in the PIEZO1 story", children: "Every mouse valve result above is about the lymphatic system. I retrieved no source showing PIEZO1 is required for venous valve development. The venous inference is mine by analogy, and analogy is not evidence. Confirming or refuting it is listed under next experiments." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "One bridge worth noting, because the next section builds on it: PIEZO1 sits upstream of FOXO1. Protein-truncating PIEZO1 variants carry OR 1.7 in varicose veins (https://pubmed.ncbi.nlm.nih.gov/34358671/), PIEZO1 is the top gene in UK Biobank exome collapsing at P 5.05e-31 (https://pubmed.ncbi.nlm.nih.gov/38980841/), PIEZO1 drives ANGPT2 exocytosis through ADAM17 and TIE1 into PI3K/AKT, which exports FOXO1 from the nucleus (https://pubmed.ncbi.nlm.nih.gov/38747287/), and in venous endothelium oscillatory shear reduces phosphorylated FOXO1 with Piezo1 feeding PI3K-AKT-FOXO1 and KLF2 (https://pubmed.ncbi.nlm.nih.gov/41055734/). That gives a signalling route from the strongest varicose-vein gene to a repressor of the valve programme. It does not close the gap above: none of it shows PIEZO1 is required for venous valve development." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Sources: https://pmc.ncbi.nlm.nih.gov/articles/PMC4568316/ , https://pmc.ncbi.nlm.nih.gov/articles/PMC4578306/ , https://pmc.ncbi.nlm.nih.gov/articles/PMC6294938/ , https://pmc.ncbi.nlm.nih.gov/articles/PMC6483520/ , https://pmc.ncbi.nlm.nih.gov/articles/PMC9308715/ , https://pmc.ncbi.nlm.nih.gov/articles/PMC11233024/" })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Pathways the GWAS themselves name", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Table,
              {
                columns: ["Study", "Pathways stated in the abstract", "Source"],
                rows: [
                  ["Fukaya 2018", "Vascular development; skeletal and limb biology", "PMC6400474"],
                  ["Shadrina 2019", "Gene categories related to abnormal vasculogenesis", "PMC6490943"],
                  ["Ahmed 2022", "Extracellular matrix biology, inflammation, (lymph)angiogenesis, vascular smooth muscle cell migration, apoptosis", "PMC9163161"],
                  ["MVP 2023", "Endothelial shear flow disruption, inflammation, vascular remodeling, angiogenesis", "doi 10.1038/s44161-022-00196-5"],
                  ["FinnGen 2023", "GJD3 as a connexin-modulating therapeutic strategy; no pleiotropy observed for the protective variant", "PMC9849365"],
                  ["Exome 2024", "Pleiotropy of varicose vein genes with body size, inflammation and pulmonary function", "PMC11233024"]
                ]
              }
            ),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Note how consistently shear stress, extracellular matrix and smooth muscle recur across independent cohorts. That convergence is the strongest statement this page can make about mechanism, and it is still a pathway-level statement, not a gene-level one." })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Valve development and transcription factors", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Several transcription factors appear in the association tables: NFATC2 (p 7e-13 Fukaya, 1e-16 FinnGen), GATA2-AS1 (4e-12 and 6e-11), EBF1 (3e-16 and 1e-18), SOX18 (2e-10), HDAC7 (8e-11 and 1e-17) and KLF2 (3e-8 in FinnGen). KLF2 and HDAC7 are both shear-responsive in the wider vascular literature, which fits the mechanosensation theme, but I did not retrieve a source making that link for this disease." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "danger", lead: "FOXC2, PROX1 and NFATC1 are not supported here", children: "I could not retrieve a primary source tying FOXC2, PROX1 or NFATC1 to varicose veins. The only FOXC2 item found is a 2005 sibling-pair linkage study (https://europepmc.org/article/MED/15744037), whose title reports linkage to the FOXC2 region of chromosome 16; I retrieved the title only, not the full text, and linkage to a region is much weaker evidence than an association to a variant. PROX1 and NFATC1 appear in none of the association tables or abstracts I opened. Their presence in valve biology generally is real, but on this disease this page has nothing." })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Extracellular matrix and vein wall integrity", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "FBLN7 (fibulin-7, rs2872109 p 1e-10 in FinnGen, and a rare-variant gene in the 2024 exome study), ITGA6 (rs56011402 p 3e-9), TGFB2 and TGFBR3 are the matrix-facing loci with retrieved effect sizes. The MMP-driven collagen and elastin degradation account in PMC8270011 is the mechanistic narrative these loci would plug into, but no retrieved source connects a specific locus to a specific MMP finding." }) })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Novel inference: FOXO1 and venous valve neogenesis", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "danger", lead: "Hypothesis, not a finding", children: "Nothing in this section has been tested. No venous valve has ever been shown to grow in an adult mammal by any intervention; every valve-growth result behind the idea is lymphatic, murine and low-pressure; and the central premise, that FOXO1 is present and active in adult venous valve endothelium, appears unreported. Read the weaknesses below before the evidence chain." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "The claim: transient, locally delivered, selective FOXO1 inhibition may de-repress the FOXC2 and PROX1 valve-forming programme in adult venous valve endothelium and induce additional venous valve leaflets. If it held, it would be the first non-ablative, non-prosthetic approach to chronic venous disease and its recurrence problem. It is an inference assembled from six published premises, none of which is about growing a venous valve." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Why it would matter: ablation does not solve recurrence, with neovascular vessels the largest recurrence type after endovenous thermal ablation at 57.7% of saphenofemoral junction region recurrences at three years (https://pubmed.ncbi.nlm.nih.gov/32361003/). The prosthetic venous valve field has produced no approved device in forty years, failing through thrombosis on foreign surfaces, leaflet stiffening from intimal hyperplasia, leaflet fusion to the wall, immunogenic rejection, migration and endothelial loss during crimping (https://pmc.ncbi.nlm.nih.gov/articles/PMC13107922/). The most advanced device, VenoValve, reported 12-month patency of 98.4% alongside a 30.7% perioperative major adverse event rate including nine ipsilateral deep vein thromboses (https://pmc.ncbi.nlm.nih.gov/articles/PMC12553046/). A grown autologous leaflet would in principle avoid most of those failure modes, which is an argument from the prosthetic field's own record and not evidence for this mechanism." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Evidence chain", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Premise", "What the source establishes", "Source"],
              rows: [
                ["P1 Shared programme", "Venous and lymphatic valves share the FOXC2, NFATC1 and PROX1 transcriptional programme.", "PMID 26953188; PMID 40553105"],
                ["P2 Human loss of function", "FOXC2 mutation carriers have venous valve number 0.25 +/- 0.32 of controls and leaflet length 0.44 +/- 0.25; GJC2 carriers 0.38 +/- 0.46 and 0.61 +/- 0.28; all P<0.0005, with documented saphenous reflux. Ultrasound reproducible at ICC 0.90 for number and 0.94 for length.", "Lyons 2017 J Exp Med, PMC5551565"],
                ["P3 FOXO1 is the repressor", "Embryonic and postnatal Foxo1 ablation in lymphatic endothelium induced additional valves in postnatal and adult mice in multiple tissues, and completely restored valve number and function in Foxc2 heterozygotes. Independently, FOXO1 represses lymphatic valve formation and maintenance via PRDM1: endothelial deletion raises valve number, overexpression lowers it.", "Scallan and Srinivasan 2021 JCI, jci.org/articles/view/142341; Niimi 2021 Cell Reports, PMID 34852224"],
                ["P4 Pharmacologically reachable", "The FOXO1 inhibitor AS1842856 injected into Foxc2 heterozygous mice for two weeks significantly raised lymphatic valve number, and in cultured human lymphatic endothelial cells raised FOXC2, GATA2, KLF4, ITGA9 and GJA4.", "Jung 2022 Front Cell Dev Biol, PMC9890395"],
                ["P5 Connects to the vein genetics", "PIEZO1, the strongest rare-variant signal in varicose veins, sits upstream of FOXO1: PTVs OR 1.7, exome collapsing P 5.05e-31, PIEZO1 to ANGPT2 to ADAM17/TIE1 to PI3K/AKT driving FOXO1 nuclear export, and venous oscillatory shear reducing phosphorylated FOXO1.", "PMID 34358671; PMID 38980841; PMID 38747287; PMID 41055734"],
                ["P6 Programme still live in adult veins", "Perivalvular endothelium is FOXC2-high and PROX1-high in adult mice and in healthy human saphenous vein, and loses both within 72 hours of flow reduction, so it is actively maintained. PROX1 stains the adult human venous valve leaflet. In living adult humans, rapid-cycling compression raised FOXC2 and PROX1 at valve endothelium and reduced deep vein thrombosis versus standard care.", "Welsh and Kahn 2019 JCI, PMC6877343; Bazigou and Makinen 2011 JCI, PMC3223924; Blood 2026, europepmc.org/article/MED/42611796"]
              ]
            }
          ) }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Why it could be wrong", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Eight objections, each of which could end the idea. W1 and W3 matter most: the thing proposed has never happened, and the molecule proposed as the brake has not been shown to be there." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Rows,
              {
                rows: [
                  { title: "W1 No precedent in any adult mammal", detail: "Venous valve neogenesis has never been documented by any intervention. A 2025 source states venous valves do not regenerate or self-repair and that the only remedies are valvuloplasty, transplantation or implanted devices. The surgical neovalve rearranges existing intima; it is not new tissue.", meta: "PMC12658363" },
                  { title: "W2 Wrong system, wrong species, wrong pressure", detail: "All valve-growth results are lymphatic, murine and mesenteric or dermal. Lymphatics run at a few mmHg; a standing human great saphenous vein sees roughly 80 to 90 mmHg. The transfer is unproven.", meta: "Scallan 2021; Niimi 2021" },
                  { title: "W3 The central premise is unfilled", detail: "FOXO1 expression and activity in adult venous valve endothelium appears unreported. The hypothesis assumes a repressor is present to remove. That is an unfilled premise, not a refutation, and Stage 2 below is the test.", meta: "No source retrieved" },
                  { title: "W4 The one adult venous manipulation on record was inert", detail: "Foxc2 deletion induced at 4 weeks left venous valve length unchanged at 6 and 28 weeks, leading those authors to conclude Foxc2 is not required for venous valve maintenance, possibly with FOXC1 compensation.", meta: "Lyons 2017, PMC5551565" },
                  { title: "W5 Competence is geometry and tone, not only leaflets", detail: "In isolated mouse cervical veins with spontaneous tone, 11 of 14 valves closed below a 7 cmH2O adverse gradient; with tone abolished only 4 of 14 closed and 7 were incompetent at all pressures, back-leak pressure rising from about 0.2 to about 4 cmH2O. In a dilated low-tone varicose vein even normal valves fail.", meta: "Davis 2025 Function, PMC12658363" },
                  { title: "W6 An extra leaflet may not be a working leaflet", detail: "There is no evidence that a supernumerary or ectopic venous leaflet would be competent. In silico, a bicuspid valve with one atrophic leaflet fails because the healthy partner over-rotates, and a stiff leaflet creates a high-shear jet; leaflets must be matched and correctly compliant.", meta: "PMC6398833" },
                  { title: "W7 Safety cuts against the mechanism itself", detail: "Endothelial FOXO1 deletion causes endothelial hyperproliferation, hyperplasia and vessel enlargement, and vessel diameter is exactly what must not increase per W5. Prolonged AS1842856 reduces healthy bone marrow pre-B cells dose-dependently and FOXO1 is required for CAR T cell fitness, so chronic systemic inhibition is unacceptable; against that, adult mice tolerated a month of FOXO1 inhibitor without major side effects. Implication: short-course, local, catheter-delivered only.", meta: "Wilhelm 2016 Nature, PMC5380221" },
                  { title: "W8 The tool compound is flawed", detail: "A 2021 profiling study found AS1842856 has substantial FOXO1-independent effects: active in FOXO1-deficient cells and animals, inhibits FOXO3 and FOXO4 reporters, paradoxically activates FOXA2, inhibits constitutively driven luciferase, and is only 5- to 18-fold selective. Compound 10 is over 200-fold selective and inert in FOXO1-null models, so P4 should be replicated with it.", meta: "Molecular Metabolism 2021, volume 43" }
                ]
              }
            )
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Staged path, each stage a kill test", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Steps,
            {
              steps: [
                { title: "Stage 1: count venous valves in archived Foxo1-deleted tissue", detail: "The JCI study used a Prox1-CreERT2 driver described as deleting Foxo1 from lymphatic but not blood endothelium, but venous valve endothelium is PROX1-high, which is how those cells are identified in adult human saphenous vein per P6. Venous valve endothelium was therefore plausibly recombined and simply never examined. That study also generated a pan-endothelial Foxo1 deletion, and Niimi 2021 used endothelial-specific deletion; both scored lymphatic valves only. Counting femoral and saphenous valves in archived tissue from these lines may answer the central question with no new animals. The recombination claim is an inference about what those drivers would reach, not something the original authors stated. Killed if venous valve number and leaflet length are unchanged in a line where recombination in venous valve endothelium is confirmed." },
                { title: "Stage 2: is FOXO1 even there", detail: "Establish whether FOXO1 is expressed and transcriptionally active in adult venous valve endothelium, mouse and human saphenous vein. Closes W3. Killed if no FOXO1 protein or activity is detectable in valve endothelium, because then there is no brake to release." },
                { title: "Stage 3: selective inhibition in a venous hypertension model", detail: "Use compound 10 rather than AS1842856, per W8. Endpoints: venous valve number and leaflet length, with vein diameter and tone measured alongside per W5 and W7. Killed if valve number is unchanged, or if diameter increases, since an enlarged vein defeats the purpose even with new leaflets." },
                { title: "Stage 4: competence under a standing column", detail: "If valves form, test closure and back-leak at physiological standing-column pressures rather than lymphatic pressures, addressing W2 and W6. Killed if new leaflets fail to close, or leak, at 80 to 90 mmHg." }
              ]
            }
          ) }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Pharmacology and prior art", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Properties,
            {
              items: [
                { label: "Clinical state", value: "No FOXO1-directed compound has entered a human trial in any indication." },
                { label: "Furthest advanced", value: "Forkhead Biotherapeutics, a Columbia University spinout, with compound 10, FBT432 and FBT374, all preclinical and aimed at diabetes (https://synapse.patsnap.com/organization/b548933ad3183824d881d020e9801e00)." },
                { label: "Tool compound", value: "AS1842856, introduced by Nagashima and colleagues, Molecular Pharmacology 2010, 78:961-970; orally active, IC50 33 nM, developed for type 2 diabetes (https://molpharm.aspetjournals.org/content/78/5/961). Not selective enough for a decisive experiment, per W8." },
                { label: "Prior art", value: "A scoped search found no prior proposal of FOXO1 inhibition for venous valves or varicose veins. The only located patent on a new AS1842856 application covers diabetic wound healing, not vascular or valve use (https://patents.google.com/patent/CN105853421A/en). Stated factually; no priority claim is made." },
                { label: "Write-ups", value: "A formal hypothesis paper and a plain-language version were delivered in chat as foxo1-venous-valve-hypothesis.pdf and foxo1-venous-valve-explained.pdf." }
              ]
            }
          ) }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Section, { heading: "Sources for the FOXO1 inference", children: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            LinkCards,
            {
              links: [
                { title: "Scallan and Srinivasan 2021, JCI", site: "Foxo1 ablation induces additional lymphatic valves and rescues Foxc2 heterozygotes", href: "https://www.jci.org/articles/view/142341" },
                { title: "Niimi 2021, Cell Reports", site: "FOXO1 represses lymphatic valve formation and maintenance via PRDM1", href: "https://pubmed.ncbi.nlm.nih.gov/34852224/" },
                { title: "Jung 2022, Front Cell Dev Biol", site: "AS1842856 raises lymphatic valve number in Foxc2 heterozygous mice", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC9890395/" },
                { title: "Lyons 2017, J Exp Med", site: "FOXC2 and GJC2 mutations give fewer, shorter human venous valves", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC5551565/" },
                { title: "Welsh and Kahn 2019, JCI", site: "FOXC2 and PROX1 actively maintained at adult venous valve endothelium", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC6877343/" },
                { title: "Bazigou and Makinen 2011, JCI", site: "PROX1, VEGFR3 and integrin alpha-9 on venous valves", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC3223924/" },
                { title: "Blood 2026", site: "Rapid-cycling compression raises FOXC2 and PROX1 in living adult humans", href: "https://europepmc.org/article/MED/42611796" },
                { title: "Davis 2025, Function", site: "Valve competence depends on venous tone, not leaflets alone", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC12658363/" },
                { title: "Leaflet mechanics in silico", site: "Mismatched or stiff leaflets fail", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC6398833/" },
                { title: "Wilhelm 2016, Nature", site: "Endothelial FOXO1 deletion causes hyperproliferation and vessel enlargement", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC5380221/" },
                { title: "VenoValve outcomes", site: "12-month patency 98.4%, 30.7% major adverse events", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC12553046/" },
                { title: "Prosthetic venous valve review", site: "Forty years, no approved device, and the failure modes", href: "https://pmc.ncbi.nlm.nih.gov/articles/PMC13107922/" },
                { title: "Recurrence after thermal ablation", site: "Neovascular vessels 57.7% of SFJ-region recurrences at 3 years", href: "https://pubmed.ncbi.nlm.nih.gov/32361003/" },
                { title: "PIEZO1 to FOXO1 signalling", site: "ANGPT2, ADAM17/TIE1, PI3K/AKT and FOXO1 nuclear export", href: "https://pubmed.ncbi.nlm.nih.gov/38747287/" },
                { title: "Venous shear and FOXO1", site: "Oscillatory venous shear, Piezo1, PI3K-AKT-FOXO1 and KLF2", href: "https://pubmed.ncbi.nlm.nih.gov/41055734/" },
                { title: "PIEZO1 protein-truncating variants", site: "OR 1.7 in varicose veins", href: "https://pubmed.ncbi.nlm.nih.gov/34358671/" },
                { title: "Shared valve programme", site: "FOXC2, NFATC1 and PROX1 across venous and lymphatic valves", href: "https://pubmed.ncbi.nlm.nih.gov/26953188/" }
              ]
            }
          ) })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Mendelian randomisation", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Exposure", "OR per 1 SD (95% CI)", "Direction", "Source"],
              align: ["start", "end", "start", "start"],
              rows: [
                ["Body mass index", "1.39 (1.27-1.52)", { text: "Increases risk", tone: "danger" }, "PMC8751841"],
                ["Height", "1.34 (1.25-1.43)", { text: "Increases risk", tone: "danger" }, "PMC8751841"],
                ["Circulating iron", "1.24 (1.16-1.33)", { text: "Increases risk", tone: "danger" }, "PMC8751841"],
                ["Smoking initiation", "1.12 (1.04-1.22)", { text: "Increases risk", tone: "danger" }, "PMC8751841"],
                ["Circulating zinc", "0.97 (0.95-0.98)", { text: "Protective", tone: "success" }, "PMC8751841"],
                ["Circulating calcium", "0.75 (0.62-0.92)", { text: "Protective", tone: "success" }, "PMC8751841"],
                ["Height (independent replication)", "1.26", { text: "Increases risk", tone: "danger" }, "PMC6400474"]
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Yuan 2021 in JAHA used UK Biobank (8,763 cases, 352,431 non-cases) and FinnGen (13,928 cases, 153,951 non-cases): https://pmc.ncbi.nlm.nih.gov/articles/PMC8751841/ . A protective effect of systolic blood pressure did not survive adjustment for genetically predicted height, which is a useful reminder that these exposures are correlated." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Fukaya separately found height causal by MR at OR 1.26, p 2.07e-16, after observing a hazard ratio of 1.74 (1.51-2.01) for the top versus bottom height quartile. Shadrina 2019 reports MR evidence for causal effects of plasma MICB and CD209 protein levels and of waist and hip circumference, height, weight, fat and fat-free mass, and genetic correlation (not MR) with standing job and heavy labour." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { lead: "What MR does and does not establish", children: "MR uses genetic variants as instruments for a lifelong exposure. It is robust to reverse causation and to most confounding, because genotype is fixed at conception. It rests on three assumptions that cannot all be tested: the instrument must affect the exposure, must not affect the outcome by any other route (no horizontal pleiotropy), and must not share a confounder with the outcome. It estimates a lifelong average effect, so it does not tell you that losing weight at fifty will shrink an existing varicose vein. And the standing-occupation link on this page is a genetic correlation, which is weaker still: it says the two traits share genetic architecture, not that one causes the other." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Editing strategies and delivery", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "warning", lead: "This whole section is speculative", children: "No gene-editing therapy for varicose veins exists, has been trialled, or has been proposed in any source I retrieved. What follows is a design exercise built on the genetics above, with the reasoning shown so it can be attacked." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "The delivery argument is the one genuinely favourable fact here, and it is a contrast with the PSC work. In primary sclerosing cholangitis the cholangiocyte is hard to reach. The great saphenous vein is not: endovenous thermal ablation and sclerotherapy already place a catheter inside the target vessel lumen routinely, as standard care (management described as surgical ablation in https://pmc.ncbi.nlm.nih.gov/articles/PMC9163161/ and as sclerotherapy and surgical removal in https://pmc.ncbi.nlm.nih.gov/articles/PMC8270011/ ). A local delivery step added to an existing procedure, with the segment temporarily isolated by tourniquet and the vein due for destruction anyway in the ablation case, is a far more plausible route than systemic delivery to most tissues." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "That favourable logistics argument sits against an unfavourable indication argument, which should be stated plainly: the standard procedure already works mechanically, so an editing approach has to beat ablation rather than fill a vacuum. The honest target is not the vein being ablated but recurrence and the untreated contralateral or deeper system, and chronic venous insufficiency with ulceration where mechanical options run out." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Target", "Hypothesis", "Modality", "Why, and the main objection"],
              rows: [
                ["FOXO1", "De-repress the valve programme for leaflet neogenesis", "Local short-course selective inhibitor (compound 10) or local CRISPRi of FOXO1", "Strongest novel-inference candidate on the page, and the only one that proposes building tissue rather than protecting it. Objection: W1 to W8 in the FOXO1 section above, chiefly that no venous valve has ever been grown in an adult mammal and that FOXO1 in adult venous valve endothelium is unreported; the modality must stay vessel-local and short-course because endothelial FOXO1 loss enlarges vessels, and AS1842856 is not selective enough to test it."],
                ["PIEZO1", "Restoring or enhancing mechanosensing in venous endothelium improves valve competence", "CRISPRa, or small-molecule agonist (Yoda1) as the non-editing comparator", "Strongest convergent genetics on the page. Objection: gain-of-function PIEZO1 causes dehydrated hereditary stomatocytosis in humans (PMC4578306), so the therapeutic window may be narrow and the modality must stay vessel-local."],
                ["GJD3", "Phenocopy the protective p.Pro59Thr allele", "Base or prime editing ex vivo first; connexin modulation pharmacologically", "The only protective coding variant with a retrieved OR (0.62) and reported free of pleiotropy in a phenome-wide scan. Objection: low frequency and Finnish-enriched, so generalisability is unknown, and the protein-level consequence of Pro59Thr was not retrieved."],
                ["MMP axis", "Reduce collagen and elastin proteolysis in the vein wall", "Not an editing target; pharmacological", "The mechanism review's central claim (PMC8270011). Objection: no GWAS locus I retrieved names an MMP, so this is mechanism without genetic support."],
                ["KLF2 / HDAC7", "Shear-responsive transcriptional program", "CRISPRa / CRISPRi screen in venous endothelial cells, not a therapy", "Both are genome-wide significant and both sit in the shear-stress story. Objection: direction of effect is unknown, which is exactly what a screen would settle."]
              ]
            }
          )
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Open-source tool catalog", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Every link below returned HTTP 200 when checked on 4 Nov 2026." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            LinkCards,
            {
              links: [
                { title: "CRISPOR", site: "Guide design with off-target and efficiency scores", href: "https://crispor.gi.ucsc.edu/" },
                { title: "CHOPCHOP", site: "Guide design across many nucleases and genomes", href: "https://chopchop.cbu.uib.no/" },
                { title: "Cas-OFFinder", site: "Exhaustive off-target search, CPU or GPU", href: "https://github.com/snugel/cas-offinder" },
                { title: "FlashFry", site: "Fast large-scale guide discovery and scoring", href: "https://github.com/mckennalab/FlashFry" },
                { title: "inDelphi", site: "Predicts repair outcomes at a cut site", href: "https://indelphi.giffordlab.mit.edu/" },
                { title: "Lindel", site: "Indel outcome prediction", href: "https://lindel.gs.washington.edu/Lindel/" },
                { title: "FORECasT", site: "Mutational outcome prediction", href: "https://partslab.sanger.ac.uk/FORECasT" },
                { title: "BE-Hive", site: "Base editing outcome and efficiency prediction", href: "https://www.crisprbehive.design/" },
                { title: "PrimeDesign", site: "pegRNA and nicking guide design for prime editing", href: "https://github.com/pinellolab/PrimeDesign" },
                { title: "PRIDICT", site: "Prime editing efficiency prediction", href: "https://pridict.it/" },
                { title: "MAGeCK", site: "Screen analysis, gene essentiality from counts", href: "https://github.com/liulab-dfci/MAGeCK" },
                { title: "CRISPResso2", site: "Amplicon sequencing analysis of editing outcomes", href: "https://github.com/pinellolab/CRISPResso2" },
                { title: "CRISPRcleanR", site: "Copy-number bias correction in screens", href: "https://github.com/francescojm/CRISPRcleanR" },
                { title: "Ensembl REST", site: "Sequence, variants, regulatory features by API", href: "https://rest.ensembl.org/" },
                { title: "UCSC Genome Browser", site: "Genome browsing and track data", href: "https://genome.ucsc.edu/" },
                { title: "gnomAD", site: "Population allele frequencies and constraint", href: "https://gnomad.broadinstitute.org/" },
                { title: "GWAS Catalog v2 study associations", site: "Used for every beta on this page", href: "https://www.ebi.ac.uk/gwas/api/v2/studies/GCST007225/associations" },
                { title: "GWAS Catalog v2 variant associations", site: "All studies reporting one rsID", href: "https://www.ebi.ac.uk/gwas/api/v2/variants/rs11121615/associations" }
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "warning", lead: "Link note", children: "The classic Cas-OFFinder web interface at rgenome.net returned HTTP 500 when checked, so the link above points to the source repository instead. The legacy GWAS Catalog REST API is retired; use the v2 endpoints above." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Guide-RNA finder", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Paste DNA and pick a PAM. Everything runs in your browser on the text you paste; nothing is sent anywhere, and no genome is consulted." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Grid, { columns: 2, children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Input, { label: "Sequence (A, C, G, T; other characters ignored)", value: seq, onChange: setSeq }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Select, { label: "PAM / nuclease", value: pam, onChange: setPam, options: [{ value: "ngg", label: "SpCas9 NGG (20 nt, 3')" }, { value: "ng", label: "SpCas9-NG NG (20 nt, 3')" }, { value: "nngrrt", label: "SaCas9 NNGRRT (21 nt, 3')" }, { value: "tttv", label: "Cas12a TTTV (23 nt, 5')" }, { value: "nrn", label: "SpRY near-PAMless NRN (20 nt, 3')" }] })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Grid, { columns: 3, children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Properties, { items: [{ label: "Length parsed", value: clean.length + " nt" }] }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Properties, { items: [{ label: "GC content", value: clean.length ? gc(clean).toFixed(1) + "%" : "-" }] }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Properties, { items: [{ label: "Protospacers found", value: String(guides.length) + (guides.length === 40 ? " (top 40 shown)" : "") }] })
          ] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Button, { label: "Reset to demo sequence", onClick: () => setSeq("GCTAGCTGACCTGGAGTTCAGGCTGGTCACGTGACCTAGGACCTTGAGCTCAGGTTCCAGACCAGCCTGGGCAACATAGCGAGACCCCGTCTCTACAAAA") }),
          guides.length > 0 ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Table,
            {
              columns: ["Protospacer (5'->3')", "PAM", "Pos", "Strand", "GC %", "Heuristic"],
              align: ["start", "start", "end", "start", "end", "end"],
              rows: guides.map((g) => [
                /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("span", { style: mono, children: g.spacer }),
                /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("span", { style: mono, children: g.pam }),
                String(g.pos),
                g.strand,
                String(g.gc),
                String(g.score)
              ])
            }
          ) : null,
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Properties, { items: [{ label: "Reverse complement (first 400 nt)", value: /* @__PURE__ */ (0, import_jsx_runtime2.jsx)("span", { style: mono, children: rc(clean).slice(0, 400) || "-" }) }] }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "warning", lead: "The score is a heuristic, not an off-target prediction", children: "It is a simple composition rule: full marks near 50% GC, a penalty for a TTTT stretch or any homopolymer run of five, a small bonus for a G or C at the 3' end. It is not Doench, not Rule Set 2, and not any validated on-target model, and because this page has no genome it performs no off-target search whatever. Before ordering anything, re-run the candidate through CRISPOR and Cas-OFFinder against the real genome." })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Learning layer: how to read this page", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Every concept below is tied to a real number from this page. Read it once and the tables above stop being a wall of digits." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Steps,
            {
              steps: [
                { title: "A locus is not a gene", detail: "A locus is a stretch of chromosome containing an associated variant. The gene names in the first table are the Catalog's nearest-gene labels, which is a convenience, not a finding. 'GATA2-AS1' means the lead SNP sits near an antisense RNA next to GATA2; it does not establish that GATA2 is the causal gene. This is the single most common misreading of a GWAS table." },
                { title: "An odds ratio is a multiplier on the odds", detail: "GJD3 p.Pro59Thr has OR 0.62, so carrying it multiplies your odds of varicose veins by 0.62, a substantial protective effect for a single variant. The ERG variant has OR 1.09: nine percent higher odds, which is typical of common-variant GWAS hits and is nowhere near clinically predictive on its own." },
                { title: "Why an OR of 1.2 is small", detail: "Smoking raises lung cancer odds by a factor of roughly twenty. An OR of 1.2 shifts a 30% baseline risk to about 34%. It is a real biological signal and a useful pointer to a gene; it is not a test result, and it is not a prediction about any individual. Use the widget below to feel this." },
                { title: "A beta is not an odds ratio", detail: "The main table reports betas because that is what the GWAS Catalog stores for these two studies. A beta is the change in the modelled outcome per copy of the effect allele, on whatever scale the authors fitted. CASZ1's beta of 0.263 is not an OR of 0.263, and it is not an OR of 1.263 either. Converting needs the model and scale, which the association records do not state, so no conversion was done. Shadrina's betas for the same SNPs are around 0.007, roughly forty times smaller, which is the clearest possible proof that a beta is meaningless without its scale." },
                { title: "A p-value is about surprise, not size", detail: "CASZ1 at p 4e-65 is not a big effect; it is an effect measured with enormous confidence in a huge cohort. Its beta, 0.263, is the size. P-value and effect size answer different questions, and conflating them is how small effects get oversold." },
                { title: "Genome-wide significance is 5e-8, and 1e-6 does not count", detail: "A GWAS tests roughly a million independent positions, so the usual 0.05 threshold would produce 50,000 false hits. Dividing by a million gives 5e-8. This is why the 2018 Russian study's best hit at p 3.2e-05 is reported here as suggestive and nothing more, and why its MHC claim is not in the locus table." },
                { title: "Linkage disequilibrium is why you cannot name the gene", detail: "Nearby variants are inherited together in blocks, so an entire neighbourhood lights up when one variant inside it is causal. Statistically the block's variants are near-indistinguishable. That is why 'PIEZO1' in the table means 'the associated block whose nearest notable gene is PIEZO1'. PIEZO1 happens to have independent rare-variant evidence, so there the gene really is named; most rows have no such backup." },
                { title: "An eQTL links a variant to expression", detail: "An expression quantitative trait locus is a variant whose genotype correlates with how much a gene is transcribed, in a given tissue. It is the usual bridge from a non-coding GWAS hit to a gene, and it is tissue-specific: an eQTL in whole blood may say nothing about venous endothelium." },
                { title: "Fine-mapping and colocalisation break the LD tie", detail: "Fine-mapping uses the association statistics across a block to compute which variants could plausibly be causal. Colocalisation asks whether the disease signal and an eQTL signal in a tissue are driven by the same variant rather than two neighbours. Together they convert a locus into a named effector gene. For varicose veins I could not retrieve this work in vein tissue, which is why section 5 of this page is mostly a gap." },
                { title: "Effect direction and allele frequency", detail: "Every association is reported for one specific allele. 'Increase' or 'decrease' describes that allele's effect, and flipping which allele you call the reference flips the sign without changing the biology. Frequency matters too: GJD3 p.Pro59Thr is low-frequency and Finnish-enriched, which is precisely why an isolated population found it and larger mixed cohorts did not." },
                { title: "Mendelian randomisation claims causation, conditionally", detail: "Because genotype is fixed at conception, using height-associated variants as a proxy for height sidesteps reverse causation and most confounding. BMI at OR 1.39 is therefore stronger evidence of causation than any observational study. But it assumes the variants affect varicose veins only through BMI, which cannot be fully tested, and it estimates lifelong exposure, not the effect of changing anything today." }
              ]
            }
          ),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Odds ratio to absolute risk", children: [
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Varicose veins affect about a third of Western society, which makes this conversion unusually vivid: at a high baseline, a given odds ratio moves absolute risk much more than it would for a rare disease." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Grid, { columns: 2, children: [
              /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Input, { label: "Odds ratio", value: orInput, onChange: setOrInput, type: "number" }),
              /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Input, { label: "Baseline prevalence (%)", value: baseline, onChange: setBaseline, type: "number" })
            ] }),
            absRisk ? /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
              Metrics,
              {
                metrics: [
                  { value: parseFloat(baseline).toFixed(1) + "%", label: "Baseline risk" },
                  { value: absRisk.p1.toFixed(1) + "%", label: "Risk with this odds ratio" },
                  { value: (absRisk.delta >= 0 ? "+" : "") + absRisk.delta.toFixed(1) + " pts", label: "Absolute change", tone: absRisk.delta >= 0 ? "danger" : "success" }
                ]
              }
            ) : null,
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Try the real numbers: 0.62 for GJD3, 1.09 for the ERG female-specific variant, 1.39 for genetically predicted BMI, 1.34 for height. At a 30% baseline the ERG variant shifts risk by under three points, while GJD3 shifts it by roughly nine in the protective direction. Converting the betas in the main table this way is not possible, for the reason given above." }),
            /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "The arithmetic: odds equals p divided by one minus p; multiply odds by the odds ratio; convert back with p equals odds divided by one plus odds." })
          ] })
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Open questions and what is not verified", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Callout, { tone: "danger", lead: "Read this before quoting anything above", children: "These are the honest gaps in this page, listed so they cannot be mistaken for findings." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            NumberedList,
            {
              items: [
                "No odds ratios for the main loci. The GWAS Catalog holds betas for Fukaya and FinnGen, and the papers' supplementary tables were not pulled. Every OR on this page comes from an abstract that stated one.",
                "HFE and SOX9 have no retrieved effect size. They are named as prioritised genes in the Shadrina 2019 abstract and appear in no association record I retrieved.",
                "MTHFR has no retrieved source of any kind linking it to varicose veins. It is listed here only because it was asked about.",
                "The Million Veteran Program 139-locus study is paywalled. Its locus table, author list and effect sizes are unretrieved; only its abstract informs this page.",
                "No fine-mapping or eQTL colocalisation in vein wall or venous endothelium was retrieved. Fukaya ran eQTL analysis, Ahmed mapped 237 genes and MVP prioritised targets with proteomic and transcriptomic MR, but I have no effector-gene list from any of them. Absence here means unretrieved, not nonexistent.",
                "Single-cell work is thin. One 2026 study (PMID 42349529) implicates CCL2-mediated macrophage-endothelial interaction; abstract only, and it names a pathway rather than resolving a GWAS locus.",
                "No source shows PIEZO1 is required for venous valve development. All retrieved valve work is lymphatic.",
                "FOXO1 expression and activity in adult venous valve endothelium appears unreported. The FOXO1 hypothesis on this page assumes a repressor is present to remove, which is an unfilled premise rather than a refuted one.",
                "Whether archived Prox1-CreERT2 and pan-endothelial Foxo1-deleted tissue already answers the venous valve count is unknown. Those studies scored lymphatic valves only, and the claim that venous valve endothelium was recombined is an inference from its PROX1-high identity, not something the original authors stated.",
                "FOXC2, PROX1 and NFATC1 have no retrieved primary source tying them to this disease, beyond a 2005 FOXC2-region linkage study whose title alone was retrieved.",
                "Reflux hemodynamics is qualitative here. No retrieved source supplied ambulatory venous pressure figures, duplex reflux-time thresholds, or valve histology.",
                "Cases were not stated in the Shadrina 2019 and 2024 exome abstracts, so those cells read 'not stated' rather than carrying a guess.",
                "Heritability of ~17%, the $14.9B cost and the one-third prevalence all trace to a single source, the Ahmed 2022 abstract. The 2005 epidemiology review gives far wider prevalence ranges, so the one-third figure should be read as one study's framing."
              ]
            }
          )
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsxs)(Section, { heading: "Next experiments", children: [
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "Each is falsifiable, names a target and names a tool. The first four are the FOXO1 staged path, cheapest kill test first." }),
          /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(
            Steps,
            {
              steps: [
                { title: "Count venous valves in archived Foxo1-deleted tissue", detail: "Stage 1 of the FOXO1 path and the cheapest test on this page: re-examine archived material from the Prox1-CreERT2 and pan-endothelial Foxo1 deletion lines (Scallan and Srinivasan 2021, https://www.jci.org/articles/view/142341) and the endothelial-specific line in Niimi 2021 (PMID 34852224), counting femoral and saphenous venous valves that were never scored. Prediction: extra or longer venous valves where recombination reached PROX1-high venous valve endothelium. Falsified if valve number and length are unchanged in a confirmed-recombined line. No new animals required." },
                { title: "Establish whether FOXO1 is in adult venous valve endothelium at all", detail: "Stage 2: stain and assay FOXO1 expression and transcriptional activity in mouse and human saphenous vein valve endothelium. Prediction: FOXO1 is present and nuclear in quiescent valve endothelium. Falsified, and the hypothesis dies, if no FOXO1 protein or activity is detectable, because then there is no repressor to remove." },
                { title: "Inhibit FOXO1 selectively in a venous hypertension model", detail: "Stage 3: compound 10 rather than AS1842856, which is only 5- to 18-fold selective. Endpoints: venous valve number and leaflet length, with vein diameter and tone measured alongside. Prediction: valve number rises without diameter increasing. Falsified if valve number is unchanged, or if the vein enlarges, which would defeat the purpose per the tone and geometry data in PMC12658363." },
                { title: "Test whether a new leaflet closes under a standing column", detail: "Stage 4, only if valves form: measure closure and back-leak at 80 to 90 mmHg rather than lymphatic pressures. Prediction: new leaflets close and hold. Falsified if they fail or leak, which would mean the lymphatic result does not transfer to the venous pressure regime." },
                { title: "Settle the PIEZO1 venous valve question", detail: "Conditional Piezo1 deletion in venous endothelium, then count and image saphenous and femoral valves. Prediction: if the lymphatic result (PMC6294938) generalises, valve number falls and reflux appears on ultrasound. If valves are normal, the central inference of this page is wrong and should be removed. Tool: existing Lyve1Cre and Tie2Cre lines plus a venous-restricted driver; no editing required." },
                { title: "Resolve the CASZ1 locus to a gene", detail: "CASZ1 has by far the largest effect on this page (beta 0.263, p 4e-65) and the weakest mechanistic story. Fine-map the block with the GWAS Catalog summary statistics and colocalise against eQTLs from venous endothelial cells. Prediction: a single credible-set variant colocalises with CASZ1 expression. Falsified if the credible set spans a neighbour. Tool: GWAS Catalog v2 associations plus any venous eQTL panel; susie or coloc." },
                { title: "Ask what GJD3 Pro59Thr actually does", detail: "Prime-edit the protective allele into primary venous endothelial cells, then assay gap-junction coupling by dye transfer and monolayer integrity under cyclic stretch. Prediction: the protective allele alters coupling measurably. Falsified if coupling is unchanged, which would mean the OR of 0.62 reflects something other than channel function. Tools: PrimeDesign and PRIDICT to build the pegRNA, CRISPResso2 to quantify installation." },
                { title: "Screen the shear-response program", detail: "CRISPRi screen across the genome-wide significant genes (KLF2, HDAC7, NFATC2, EBF1, GATA2, SOX18, FBLN7, ITGA6) in venous endothelial cells under oscillating shear, reading out valve-identity markers. Prediction: knockdown of shear-responsive factors collapses valve-identity expression. Tools: MAGeCK for the counts, CRISPRcleanR for copy-number bias." },
                { title: "Test the PIEZO1 window pharmacologically before touching the genome", detail: "Yoda1 on venous endothelial monolayers across a dose range, measuring calcium flux and valve-marker induction. Prediction: a dose window exists that induces valve markers without the membrane effects implied by the gain-of-function stomatocytosis phenotype (PMC4578306). This is the cheap experiment that should precede any CRISPRa design." },
                { title: "Check whether the ablation catheter can deliver anything", detail: "In an explanted or large-animal saphenous segment, perfuse a reporter construct under tourniquet isolation for the dwell time of a sclerotherapy injection and measure endothelial transduction. Prediction: luminal access is sufficient for endothelial-restricted delivery. This is the experiment that decides whether the whole delivery argument in this page survives." }
              ]
            }
          )
        ] }),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Divider, {}),
        /* @__PURE__ */ (0, import_jsx_runtime2.jsx)(Text, { children: "All genetic figures retrieved 4 November 2026 from the GWAS Catalog v2 API, Europe PMC and PubMed Central, each linked at the point of use. Research tool, not medical advice." })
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
