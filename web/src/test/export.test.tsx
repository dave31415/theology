import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { exportUrl, printChoice, printUrl } from "../api";
import { SavedConversation } from "../components/AnswerView";
import { TurnView, type Turn } from "../components/Chat";
import { ExportMenu } from "../components/ExportMenu";

const SID = "11111111-2222-3333-4444-555555555555";
const noop = () => {};

describe("export", () => {
  it("links each choice to the server's export, the PDF to the print page", () => {
    const html = renderToStaticMarkup(
      <ExportMenu conversation={SID} question="What is faith?" extended terse={false} />,
    );
    expect(html).toContain("This answer, as Markdown");
    expect(html).toContain("The whole conversation, as PDF");
    expect(html).toContain(`href="/api/export/${SID}?format=md&amp;question=What+is+faith%3F&amp;extended=true"`);
    expect(html).toContain(`href="/export/${SID}?format=print&amp;question=What+is+faith%3F&amp;extended=true&amp;whole=true"`);
    expect(html).not.toContain("Regular version");
    expect(renderToStaticMarkup(<ExportMenu conversation={SID} question="Q" extended={false} terse />)).toContain(
      "The Regular version of this answer is exported.",
    );
  });

  it("reads the print page's choice back from its address", () => {
    const c = { conversation: SID, question: "Is it ever finished?", extended: true, whole: true };
    const url = new URL(printUrl(c), "http://theo.test");
    expect(printChoice(url)).toEqual(c);
    expect(printChoice({ pathname: "/", search: "" })).toBeNull();
    expect(exportUrl({ conversation: SID })).toBe(`/api/export/${SID}?format=md`);
  });

  it("is under each answer and in saved conversations", () => {
    const turn: Turn = { question: "What is faith?", text: "Trust in Christ.", steps: [], read: [], streaming: false,
                         conversation: SID };
    const answer = renderToStaticMarkup(
      <TurnView turn={turn} details={false} busy={false} onPassage={noop} onRefresh={null} onLength={noop} canDeeper />,
    );
    expect(answer).toContain("Create public link");
    expect(answer).toContain('class="export-menu"');
    const saved = renderToStaticMarkup(
      <SavedConversation markdown={"# Faith\n\n---\n\n## What is faith?\n\nTrust in Christ."} conversation={SID} onPassage={noop} />,
    );
    expect(saved).toContain('class="export-menu"');
    // not while answering, nor without a conversation to export from
    expect(renderToStaticMarkup(
      <TurnView turn={{ ...turn, streaming: true }} details={false} busy onPassage={noop} onRefresh={null} onLength={noop} canDeeper />,
    )).not.toContain("export-menu");
  });
});
