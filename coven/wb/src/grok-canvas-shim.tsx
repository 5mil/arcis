// Minimal static re-implementation of the "grok/canvas" components that the two
// Crspy workbench canvases use, so their original TSX compiles unchanged into a
// CSP-clean bundle for the coven console. Rendering only: no network, no storage.
import React, { createContext, useContext, Children, useState as rUseState } from "react";
export { Fragment, useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
export type { ChangeEvent, CSSProperties, ReactNode } from "react";
type RN = React.ReactNode;

const Depth = createContext(0);
const InCell = createContext(false);
const cx = (...a: (string | false | null | undefined)[]) => a.filter(Boolean).join(" ");

export function useGrokTheme() {
  return {
    font: { mono: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace", sans: "system-ui, sans-serif", code: { fontSize: "12.5px" } },
    text: { primary: "var(--tx)", secondary: "var(--mu)", tertiary: "var(--mu)" },
    dataviz: ["#58a6ff", "#bc8cff", "#3fb950", "#d29922", "#f85149", "#39c5cf"],
    tone: { success: "var(--pos)", warning: "var(--warn)", danger: "var(--neg)" },
  };
}

export function Page(p: { title: string; summary?: string; width?: string; children?: RN }) {
  return (
    <div className={cx("wb-page", p.width && "wb-w-" + p.width)}>
      <h1 className="wb-title">{p.title}</h1>
      {p.summary ? <p className="wb-summary">{p.summary}</p> : null}
      {p.children}
    </div>
  );
}

export function Section(p: { heading?: string; id?: string; caption?: string; actions?: RN; collapsible?: boolean; defaultOpen?: boolean; children?: RN }) {
  const d = useContext(Depth);
  const cell = useContext(InCell);
  const H = (cell ? "h4" : d === 0 ? "h2" : "h3") as "h2";
  const head = p.heading ? (
    <div className="wb-sec-head">
      <H className={cx("wb-h", cell && "wb-h-cell")}>{p.heading}</H>
      {p.actions ? <div className="wb-actions">{p.actions}</div> : null}
    </div>
  ) : null;
  const body = (
    <Depth.Provider value={d + 1}>
      <InCell.Provider value={false}>
        {p.caption ? <p className="wb-caption">{p.caption}</p> : null}
        <div className="wb-sec-body">{p.children}</div>
      </InCell.Provider>
    </Depth.Provider>
  );
  if (p.collapsible && p.heading) {
    return (
      <details className="wb-section" id={p.id} open={p.defaultOpen}>
        <summary>{head}</summary>
        {body}
      </details>
    );
  }
  return (
    <section className={cx("wb-section", d > 0 && "wb-sub")} id={p.id}>
      {head}
      {body}
    </section>
  );
}

export function Text(p: { children?: RN }) {
  return <p className="wb-text">{p.children}</p>;
}

export function Callout(p: { lead?: string; tone?: string; children?: RN }) {
  return (
    <div className={cx("wb-callout", "wb-tone-" + (p.tone || "info"))}>
      {p.lead ? <strong className="wb-lead">{p.lead}</strong> : null}
      {p.children ? <div>{p.children}</div> : null}
    </div>
  );
}

type Tone = "success" | "warning" | "danger";
export function Rows(p: { rows: readonly { lead?: string; title: string; detail?: string; meta?: string; status?: { label: string; tone?: Tone } }[] }) {
  return (
    <div className="wb-rows">
      {p.rows.map((r, i) => (
        <div className="wb-row" key={i}>
          {r.lead ? <div className="wb-row-lead">{r.lead}</div> : null}
          <div className="wb-row-main">
            <div className="wb-row-title">
              {r.title}
              {r.status ? <span className={cx("wb-status", r.status.tone && "wb-t-" + r.status.tone)}> {r.status.label}</span> : null}
            </div>
            {r.detail ? <div className="wb-row-detail">{r.detail}</div> : null}
          </div>
          {r.meta ? <div className="wb-row-meta">{r.meta}</div> : null}
        </div>
      ))}
    </div>
  );
}

function cell(c: unknown): RN {
  if (c && typeof c === "object" && !React.isValidElement(c) && "text" in (c as object)) {
    const o = c as { text: string; tone?: Tone };
    return <span className={o.tone ? "wb-t-" + o.tone : undefined}>{o.text}</span>;
  }
  return c as RN;
}
export function Table(p: { columns: readonly string[]; rows: readonly (readonly unknown[])[]; emphasis?: number; align?: readonly ("auto" | "start" | "end")[] }) {
  const al = (i: number) => (p.align && p.align[i] === "end" ? "wb-al-end" : undefined);
  return (
    <div className="wb-table-wrap">
      <table className="wb-table">
        <thead>
          <tr>{p.columns.map((c, i) => <th key={i} className={al(i)}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {p.rows.map((r, ri) => (
            <tr key={ri}>
              {r.map((c, ci) => (
                <td key={ci} className={cx(al(ci), p.emphasis === ci && "wb-emph")}>{cell(c)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

type ListItem = string | { text: RN; items?: readonly ListItem[]; bullets?: boolean };
function items(list: readonly ListItem[], ordered: boolean, marker?: string): RN {
  const L = (ordered ? "ol" : "ul") as "ul";
  return (
    <L className={cx("wb-list", marker && "wb-m-" + marker)}>
      {list.map((it, i) =>
        typeof it === "string" ? (
          <li key={i}>{it}</li>
        ) : (
          <li key={i}>
            {it.text}
            {it.items ? items(it.items, it.bullets === false, undefined) : null}
          </li>
        ),
      )}
    </L>
  );
}
export function BulletList(p: { items: readonly ListItem[]; marker?: "pro" | "con" }) {
  return <>{items(p.items, false, p.marker)}</>;
}
export function NumberedList(p: { items: readonly ListItem[] }) {
  return <>{items(p.items, true)}</>;
}
export function Steps(p: { steps: readonly { title: RN; detail?: RN }[] }) {
  return (
    <ol className="wb-steps">
      {p.steps.map((s, i) => (
        <li key={i}>
          <span className="wb-step-n">{i + 1}</span>
          <div>
            <div className="wb-step-title">{s.title}</div>
            {s.detail ? <div className="wb-step-detail">{s.detail}</div> : null}
          </div>
        </li>
      ))}
    </ol>
  );
}

export function Properties(p: { items: readonly { label: string; value: RN }[] }) {
  return (
    <dl className="wb-props">
      {p.items.map((it, i) => (
        <div className="wb-prop" key={i}>
          <dt>{it.label}</dt>
          <dd>{it.value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Grid(p: { columns?: number; joined?: boolean; plain?: boolean; children?: RN }) {
  return (
    <div className={cx("wb-grid", "wb-cols-" + (p.columns || 2), p.plain && "wb-plain")}>
      {Children.toArray(p.children).map((c, i) => (
        <div className="wb-cell" key={i}>
          <InCell.Provider value={true}>{c}</InCell.Provider>
        </div>
      ))}
    </div>
  );
}

type Opt<T extends string> = T | { value: T; label: string; count?: number };
const ov = <T extends string>(o: Opt<T>) => (typeof o === "string" ? o : o.value);
const ol = <T extends string>(o: Opt<T>) => (typeof o === "string" ? o : o.label);
export function Segmented<T extends string>(p: { options: readonly Opt<T>[]; value: T; onChange: (v: T) => void }) {
  return (
    <div className="wb-seg" role="tablist">
      {p.options.map((o) => (
        <button type="button" key={ov(o)} role="tab" aria-selected={ov(o) === p.value} className={cx("wb-seg-b", ov(o) === p.value && "on")} onClick={() => p.onChange(ov(o))}>
          {ol(o)}
          {typeof o !== "string" && o.count !== undefined ? <span className="wb-count">{o.count}</span> : null}
        </button>
      ))}
    </div>
  );
}
export function Select<T extends string>(p: { label?: string; options: readonly Opt<T>[]; value: T; onChange: (v: T) => void; placeholder?: string; disabled?: boolean }) {
  return (
    <label className="wb-field">
      {p.label ? <span className="wb-flabel">{p.label}</span> : null}
      <select value={p.value} disabled={p.disabled} onChange={(e) => p.onChange(e.target.value as T)}>
        {p.placeholder ? <option value="" disabled>{p.placeholder}</option> : null}
        {p.options.map((o) => <option key={ov(o)} value={ov(o)}>{ol(o)}</option>)}
      </select>
    </label>
  );
}
export function Input(p: { label?: string; value: string; onChange: (v: string) => void; placeholder?: string; type?: "text" | "number" }) {
  return (
    <label className="wb-field">
      {p.label ? <span className="wb-flabel">{p.label}</span> : null}
      <input type={p.type || "text"} value={p.value} placeholder={p.placeholder} spellCheck={false} onChange={(e) => p.onChange(e.target.value)} />
    </label>
  );
}
export function Toggle(p: { label?: string; value: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <label className="wb-toggle">
      <input type="checkbox" checked={p.value} disabled={p.disabled} onChange={(e) => p.onChange(e.target.checked)} />
      <span>{p.label}</span>
    </label>
  );
}
export function Button(p: { label: string; onClick: () => void; variant?: "primary" | "quiet"; disabled?: boolean }) {
  return (
    <button type="button" className={cx("wb-btn", p.variant === "quiet" && "wb-quiet")} disabled={p.disabled} onClick={p.onClick}>
      {p.label}
    </button>
  );
}
export function LinkCards(p: { links: readonly { title: string; site?: string; date?: string; href: string }[]; numbered?: boolean }) {
  return (
    <div className="wb-links">
      {p.links.map((l, i) => (
        <a key={i} className="wb-linkcard" href={/^https?:\/\//.test(l.href) ? l.href : "#"} target="_blank" rel="noopener noreferrer">
          {p.numbered ? <span className="wb-ln">{i + 1}</span> : null}
          <span className="wb-lt">{l.title}</span>
          {l.site || l.date ? <span className="wb-ls">{[l.site, l.date].filter(Boolean).join(" · ")}</span> : null}
        </a>
      ))}
    </div>
  );
}
export function TableOfContents(p: { items: readonly { label: string; id?: string; depth?: number }[]; title?: string }) {
  // Buttons (not #hash links) so the console's hash router is not disturbed.
  return (
    <nav className="wb-toc">
      <div className="wb-toc-title">{p.title || "On this page"}</div>
      {p.items.map((it, i) => (
        <button type="button" key={i} className={cx("wb-toc-i", it.depth && "wb-d" + it.depth)} onClick={() => { const el = it.id ? document.getElementById(it.id) : null; if (el) el.scrollIntoView({ behavior: "smooth", block: "start" }); }}>
          {it.label}
        </button>
      ))}
    </nav>
  );
}
export function Divider(_p: object) {
  return <hr className="wb-hr" />;
}
export function Bars(p: { bars: readonly { label: string; value: number; display: string; meta?: string }[]; emphasis?: number | "none" }) {
  const max = Math.max(...p.bars.map((b) => b.value), 1e-9);
  return (
    <div className="wb-bars">
      {p.bars.map((b, i) => (
        <div className="wb-bar" key={i}>
          <span className="wb-bar-l">{b.label}</span>
          <svg className="wb-bar-svg" viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">
            <rect x="0" y="0" height="10" width={Math.max(0.5, (100 * b.value) / max)} className={p.emphasis === i ? "wb-bar-em" : "wb-bar-r"} />
          </svg>
          <span className="wb-bar-v">{b.display}{b.meta ? <span className="wb-bar-m"> {b.meta}</span> : null}</span>
        </div>
      ))}
    </div>
  );
}
export function Metrics(p: { metrics: readonly { value: string; label: string; detail?: string; tone?: Tone }[] }) {
  return (
    <div className="wb-metrics">
      {p.metrics.map((m, i) => (
        <div className="wb-metric" key={i}>
          <div className={cx("wb-mv", m.tone && "wb-t-" + m.tone)}>{m.value}</div>
          <div className="wb-ml">{m.label}</div>
          {m.detail ? <div className="wb-md">{m.detail}</div> : null}
        </div>
      ))}
    </div>
  );
}
export const _unusedState = rUseState;
