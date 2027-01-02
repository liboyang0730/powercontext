import React from "react";
import { createRoot } from "react-dom/client";
import { MemoryWorkspace } from "./app/MemoryWorkspace";
import { TooltipProvider } from "./components/ui/tooltip";
import { desktopApi } from "./shared/ipc";
import "./generated/design-tokens.css";
import "./app/style.css";

const language = (window as any).__language;
function Probe() {
  const [state, setState] = React.useState<any>(null);
  React.useEffect(() => {
    desktopApi.state().then(setState);
  }, []);
  if (!state) return null;
  return (
    <TooltipProvider>
      <MemoryWorkspace state={state} language="en" />
    </TooltipProvider>
  );
}
createRoot(document.getElementById("root")!).render(<Probe />);
