// The subject-specific wording of the app, kept in one place. Everything else in the client
// is about chat, sources and display, and doesn't need to know what the library is about.

export const content = {
  logoAlt: "Theo — Explore theology",
  /** The welcome screen, one string per paragraph. */
  welcome: [
    "Ask a question in theology.",
    "Answers come from the library: Scripture, the Westminster Standards and other confessions, the " +
      "systematic theologies, and the specialist shelves. Every claim is cited.",
    "Click a source, a Scripture reference or a passage in an answer to open it in a side panel, " +
      "where you can read on.",
  ],
  /** Example questions; the welcome screen shows three at random (src/examples.ts). */
  examples: [
    "What is justification?",
    "Is regeneration prior to faith? Compare the authors.",
    "How did Spurgeon preach on Romans 8:28?",
    "What does the Westminster Confession say about the Lord's Supper?",
    "How do the Heidelberg Catechism and the Westminster Shorter Catechism explain the Ten Commandments?",
    "What did Calvin teach about predestination, and how does Hodge differ?",
    "How do Reformed and Baptist confessions differ on baptism?",
    "What is the covenant of works?",
    "What did Matthew Henry say about Psalm 23?",
    "How should a Christian fight against sin?",
    "What is the difference between justification and sanctification?",
    "How did the Swiss Reformation begin?",
    "What do the confessions teach about the Sabbath?",
    "What is union with Christ?",
    "What did Edwards mean by religious affections?",
    "Is the Holy Spirit's work in the Old Testament the same as in the New?",
    "What is the regulative principle of worship?",
    "What does Christ's descent into hell mean in the Apostles' Creed?",
  ],
  /** The message the owner sends with an invitation; {link}, {site}, {days} and {questions} are filled in. */
  inviteMessage:
    "I've been building a theology study tool called Theo, which answers questions about theology.\n\n" +
    "It uses texts from systematic theologies, the Reformed confessions, commentaries and sermons, with sources cited.\n\n" +
    "I'd love your feedback. Here's your invitation (it works once, for {days} days):\n{link}\n\n" +
    "After that, sign in at {site}. You get {questions} questions a day for now.\n\n" +
    "There's a Feedback button in the menu; please use it!\n\n" +
    "It's private between us friends, but not yet confidential: I can see stored conversations.",
  /** Under the favoured-shelves checkboxes in Settings › Answers. */
  shelvesNote: "Scripture and the Westminster Standards still come first; these shelves are searched as well.",
};
