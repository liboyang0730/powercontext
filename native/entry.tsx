import React from "react";
import { createRoot } from "react-dom/client";
import { TopBar } from "./app/TopBar";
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
      <TopBar
        state={state}
        language={language}
        onManageConnections={() => {}}
        onState={setState}
        onSelectScope={async (g, id) => {
          const next = await desktopApi.selectScope(g, id);
          setState(next);
          (window as any).__selected = next.active?.scope?.scope_id;
        }}
      />
    </TooltipProvider>
  );
}
createRoot(document.getElementById("root")!).render(<Probe />);
