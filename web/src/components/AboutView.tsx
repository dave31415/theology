// The About page: what Theo is and isn't, what it costs, and what it keeps. The wording is in
// src/text/about.md. No server calls, so the sign-in page can show it too.
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import about from "../text/about.md?raw";

export function AboutView() {
  return (
    <div className="about">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{about}</ReactMarkdown>
    </div>
  );
}
