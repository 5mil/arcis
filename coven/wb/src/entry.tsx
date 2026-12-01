// Bundle entry: mounts the original Crspy canvases (compiled unchanged) into a console panel.
import React from "react";
import { createRoot, Root } from "react-dom/client";
import PscApp from "./psc.canvas";
import VvApp from "./vv.canvas";
const APPS: Record<string, React.ComponentType> = { psc: PscApp, vv: VvApp };
(window as unknown as { CovenWB: unknown }).CovenWB = {
  mount(el: HTMLElement, which: string): () => void {
    const App = APPS[which];
    if (!App) throw new Error("unknown workbench " + which);
    const root: Root = createRoot(el);
    root.render(<App />);
    return () => root.unmount();
  },
};
