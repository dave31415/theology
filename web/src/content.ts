// The subject-specific wording of the app, kept in one place. Everything else in the client
// is about chat, sources and display, and doesn't need to know what the library is about.

export const content = {
  logoAlt: "Theo — Explore theology",
  welcome:
    "Ask a question in systematic theology. Answers come from the library: Scripture, the " +
    "Westminster Standards and other confessions, the systematic theologies, and the " +
    "specialist shelves. Every claim is cited.",
  examples: [
    "What is justification?",
    "Is regeneration prior to faith? Compare the authors.",
    "How did Spurgeon preach on Romans 8:28?",
  ],
  /** The message the owner sends with an invitation; {link}, {site}, {days} and {questions} are filled in. */
  inviteMessage:
    "I've been building a theology study tool called Theo, which answers questions from the Reformed " +
    "confessions, systematic theologies, commentaries and sermons, with sources cited. I'd love your " +
    "feedback. Here's your invitation (it works once, for {days} days):\n{link}\n\n" +
    "After that, sign in at {site}. You get {questions} questions a day. There's a Feedback button in the menu; " +
    "please use it! It's private between us friends, but not confidential: I can see stored conversations.",
  /** Under the favoured-shelves checkboxes in Answer preferences. */
  shelvesNote: "Scripture and the Westminster Standards still come first; these shelves are searched as well.",
};
