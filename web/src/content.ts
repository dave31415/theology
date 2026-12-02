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
  /** The About page (sidebar, and the sign-in page): a heading and its paragraphs per section. */
  about: [
    {
      heading: "What Theo is",
      paragraphs: [
        "Theo is a study tool for questions in theology. It answers from a library of texts, not from " +
          "memory: Scripture; the Westminster Confession and Catechisms in the PCA's text; other " +
          "confessions and creeds; the systematic theologies of Calvin, Hodge, Berkhof, Bavinck and " +
          "others; commentaries; Spurgeon's sermons; and shelves of church history and practical divinity.",
        "Every answer cites its sources, and you can open each one and read the passage for yourself. " +
          "The library is Reformed, from the perspective of the PCA's standards, with other traditions " +
          "(Lutheran, Baptist, Anglican, Catholic and more) there to be compared fairly.",
        "There is also a Bible reader, where you can read freely, see the commentaries and sermons on a " +
          "chapter, and ask Theo about the verses you select.",
      ],
    },
    {
      heading: "What it isn't",
      paragraphs: [
        "It isn't a general chatbot or a ChatGPT clone. Ask it about theology, Scripture, the confessions " +
          "and church history; it isn't meant for anything else.",
        "It isn't a pastor, an elder or a teacher, and it doesn't replace your own reading of Scripture " +
          "or the counsel of your church. It can be wrong: that is why it shows its sources, so you can " +
          "check them.",
      ],
    },
    {
      heading: "Getting good answers",
      paragraphs: [
        "Ask the way you would ask a well-read friend: \"What is justification?\", \"How do Calvin and " +
          "Hodge differ on…?\", \"What does the Shorter Catechism say about prayer?\". Ask a follow-up " +
          "to go further, or \"Go deeper\" for a longer answer that reads more widely.",
      ],
    },
    {
      heading: "What it costs, and why there are limits",
      paragraphs: [
        "Each answer is written by an AI model that reads through the library first, and that costs " +
          "real money: usually between 25 and 60 cents a question. For now Theo is paid for personally, " +
          "as a gift to the church, which is why there are a few free questions at first and a daily " +
          "allowance after that.",
        "If many people come to use it often, it will need some way of paying for itself, such as a " +
          "small charge for heavier use. Nothing like that exists yet; if it ever does, you'll be told " +
          "first.",
      ],
    },
    {
      heading: "Your account and your questions",
      paragraphs: [
        "Theo keeps your name, your email address (which you sign in with) and your conversations, so " +
          "you can return to them. Your questions and answers are private to you and the person who " +
          "runs Theo, who can see stored conversations in order to look after it. They aren't shared " +
          "with anyone else or used for anything but running Theo.",
        "To have your account and conversations deleted, use Feedback in the menu, or ask the person " +
          "who runs Theo.",
      ],
    },
  ],
  /** Under the favoured-shelves checkboxes in Settings › Answers. */
  shelvesNote: "Scripture and the Westminster Standards still come first; these shelves are searched as well.",
};
