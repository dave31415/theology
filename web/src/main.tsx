import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { printChoice } from "./api";
import { AuthGate } from "./components/Auth";
import { PrintView } from "./components/PrintView";
import "./styles.css";

// /export/<conversation>: an answer or conversation laid out to print or save as a PDF (ExportMenu).
const print = printChoice(window.location);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthGate>{print ? <PrintView choice={print} /> : <App />}</AuthGate>
  </StrictMode>,
);
