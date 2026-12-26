// What's new, for testers: newest first, one plain-language line per change they'll notice, written
// when the change is made (not generated from the code). No developer terms. Behind-the-scenes
// changes don't get a line. deploy/update.sh warns if the app changed and this file didn't.
export type WhatsNew = { date: string; items: string[] };

export const whatsNew: WhatsNew[] = [
  {
    date: "2026-12-26",
    items: [
      "Answers should come a little sooner: a newer, faster model now writes them, from the same library and by the same rules. If an answer seems worse than before, please send feedback.",
      "To keep Theo safe, every message is now checked before it is answered, and an account that tries to break into Theo is locked. Honest questions of every kind are as welcome as ever. About Theo says what happens to what you type.",
      "Ask Theo how to use Theo: questions such as \"How do I change the Bible version?\" or \"Who can see my questions?\" now get a quick answer in the chat. Messages about other things, such as football or the weather, get a short reply; after several in a day Theo takes an hour's break from them.",
      "The Westminster Confession and Catechisms are now the American text, as revised in 1788 and later, with proof texts throughout, the Shorter Catechism's included. It differs from the 1647 text shown before mainly on church and state (chapters 20, 23 and 31 of the Confession). To see the changes, open a section and choose Compare.",
      "Calvin on Jonah, Micah and Nahum is easier to read: beside each verse of the King James Version you now see Calvin's own version of it in English, in place of his Latin.",
    ],
  },
  {
    date: "2026-12-23",
    items: [
      "Fewer long waits: some answers were held up for a minute or more while Theo searched the library. Those searches now take seconds, or stop waiting and carry on.",
      "Questions on the main doctrines, such as baptism or union with Christ, start sooner: Theo now looks up where each book treats them ahead of time.",
    ],
  },
  {
    date: "2026-12-19",
    items: [
      "Keep a journal as you read the Bible: tap verses and choose Write, or Write beside a chapter's title. A small pencil in the margin shows where you have written; tap it to read or change your entry. My journal, in the menu, holds everything you've written, with a search box, and you can download it all. Add my template puts questions into an entry to write under; change them to your own in My journal. Other readers can't see your journal, and Theo doesn't read it.",
      "Theo is simply Reformed: its pages and answers no longer favour a particular denomination. The Westminster Standards are still its reference point, and its sources are the same.",
    ],
  },
  {
    date: "2026-12-17",
    items: [
      "Listen to the Gospel of John: in the Bible reader, each chapter of John has a Listen button beside its title that plays it read aloud by Bob Souer, from the Berean Standard Bible.",
    ],
  },
  {
    date: "2026-12-15",
    items: [
      "In the Bible reader, choose a verse to see its cross-references: the passages most often linked to it, with their words, ranked by how many readers found the link helpful. Some are marked where the Westminster divines cited the two verses together. In Read the Bible, tap verses and choose Cross-references.",
      "In the Bible reader, the list of what the library has on a passage now starts with the confessions and catechisms that use its verses as a proof text, showing the very words each one supports. Tap one to open it at that paragraph.",
      "Reading a confession or catechism: tap a footnote number to see its proof texts, with the verses written out in your Bible, under the paragraph. \"Show all proof texts\" opens every one.",
      "Compare the Westminster Confession with the Savoy Declaration, the 1689 Baptist Confession or its own 1647 original: the Compare button beside a section (or a whole chapter) marks every word that changed, struck through or underlined. From the Westminster Confession in Sources, \"Where the confessions differ\" lists every chapter that changed.",
    ],
  },
  {
    date: "2026-12-13",
    items: [
      "Signing up: if you answer the question about the church's street with its full address, house number and all, that now counts as right.",
      "Choosing a password: Theo now turns down ones that are easy to guess, such as 1234567890 or your own name. The password you already have still works.",
      "For the owner: Admin › Settings has two new limits, on how many people can sign up in a day from one place and in all. Raise the first before several people sign up together on the church's Wi-Fi.",
    ],
  },
  {
    date: "2026-12-12",
    items: [
      "Family trees now show how many ancestors (↑) and descendants (↓) each person has, beside their name: every generation that can be traced in the Bible, so you can see at a glance whose line goes on.",
      "Maps of a journey now have arrows showing which way it went, and a slider under the map to follow it: drag it, or press play, to go from stop to stop. The way so far is drawn solid and the places still ahead are faded.",
      "Every page now names Theo's owner, Dryfe Sands, LLC, at the foot.",
    ],
  },
  {
    date: "2026-12-11",
    items: [
      "For the owner: the Admin page is tidier, in three tabs (People, Activity and Settings), with \"Needs attention\" at the top listing anything waiting for you: people to approve, new feedback, answers that went wrong and sign-in problems. When something is waiting, a reminder appears wherever you are in Theo, and the Admin button shows how many.",
      "Shared pages now show the maps, family trees and timelines from the answers, so anyone you send a link to can explore them.",
      "Shared pages and exported documents now list a timeline's events with their dates, instead of showing its code.",
      "Search your past conversations: the box at the top of Past conversations finds any question or answer by its words, and opens the conversation at that place. Filters let you search only your questions, or only between two dates.",
      "Export an answer or a whole conversation: under any answer, Export saves it as a document, with its sources listed, or as a PDF ready to print, maps and family trees included.",
      "Search the library yourself: the box at the top of Sources finds passages in every book by meaning or by exact words (put a phrase in quotes), and opens them at the place. Narrow it to a shelf or an author, or choose Bible to search the verses of your Bible. A work's contents have their own box, to search within that book. Searching doesn't use up any of your questions.",
      "Timelines in answers: ask Theo for a timeline (\"Show the kings of Judah on a timeline\") and the answer includes one you can zoom and explore. Choose an event to see its verses, the people and the places. Where scholars date an event differently, such as the Exodus, the timeline shows the range and says who holds which date. Church history is there too, from the councils to the Reformation and the Westminster Assembly. Person and place pages list their events, and \"Show on a timeline\" draws them.",
      "Anyone or anywhere in the Bible has a page: choose a name in an answer, a family tree, a map or the Bible reader's new \"People and places\" list to see who they were, their entries in the Bible dictionaries, their family, the places named alongside them (or the people named at a place), and every verse that names them. Pages are free and immediate; \"Ask Theo about…\" at the foot asks a full question.",
      "A glossary: technical words in answers (like \"infralapsarian\" or \"propitiation\") are underlined. Point at one, or tap it on a phone, to see its definition in the words of Berkhof, Hodge or the Bible dictionaries, and choose More for every definition the library has and related terms. The Glossary page, beside Sources in the menu, lists them all. You can turn the underlining off in Settings › Display.",
      "Books of the Bible now open with a short introduction in the reader: who wrote the book and when, its first readers, an outline you can jump around in, its themes and key passages, and how it points to Christ, drawn from the commentators' own introductions, with their names on each point. It opens the first time you reach a book; tap its heading to open or close it. Every book has one. You can also choose a book in the reader's book list and then \"or the introduction\" to read it beside the text.",
    ],
  },
  {
    date: "2026-12-10",
    items: [
      "Family trees in answers: ask Theo for someone's family (\"Show me Abraham's family tree\") and the answer includes one you can explore. Choose anyone to see their parents, wives or husbands, children (grouped by their mother) and brothers and sisters, and keep going from there; Back retraces your steps. The ⓘ beside each person shows where Scripture says so, and notes where a link is disputed or inferred, such as Joseph's father in Matthew and Luke. In the larger family tree beside the conversation you can also search for anyone in the Bible.",
      "Maps can mark places with a star, square, triangle or diamond, with a key saying what each means. Ask, for example, \"Map Jesus' journeys, with a star wherever he performed a miracle.\"",
    ],
  },
  {
    date: "2026-12-09",
    items: [
      "Maps in answers: ask Theo to show something on a map (\"Show Paul's second journey on a map\"), and the answer includes one. Theo also draws a map by itself when the places are the point, such as a journey or where an event happened, and offers one when they're only part of the story. The maps cover the lands of the Bible, from Spain to India, and show the terrain: mountains, valleys and deserts. Places whose location is uncertain are shown as uncertain. Choose \"Larger map and details\" to open it beside the conversation, where choosing a place shows the other sites proposed for it, every verse that names it and its Bible dictionary entries.",
    ],
  },
  {
    date: "2026-12-08",
    items: [
      "Under each answer, the list of lookups Theo made is gone, leaving the answer, its sources and the passages read. While Theo is working, the line saying what it's looking up is still there.",
      "Past conversations now look the way the answers did when you asked them: the Terse, Regular and Extended tabs, Passages read, and how long each answer took. A terse version you made is kept too. (How long an answer took is shown for answers from today on.)",
      "Passages read now lists every passage an answer drew on. Some answers were showing none, even though their saved conversation listed them.",
      "A bigger text size: Settings › Display › Text size now has Extra large, for anyone who finds the text hard to read.",
      "If a conversation ever can't be saved to Past conversations, Theo now says so under the answer, so you can copy anything you want to keep. For the owner: the admin page lists answers that went wrong in the last week (errors, no answer written, not saved).",
      "Conversations are saved to Past conversations again. For a few hours on December 7 (US evening), new conversations weren't being saved; the ones we could recover are back.",
      "Answers are quicker: Theo looks things up in the library faster.",
      "You can delete a conversation: open it from Past conversations and press Delete. It's removed from Theo for good. A public link made from it keeps working, but says only that the conversation was deleted.",
    ],
  },
  {
    date: "2026-12-07",
    items: [
      "If your connection drops while Theo is answering (say your phone moves from Wi-Fi to mobile data), the answer carries on and appears once you're reconnected, instead of stopping with an error.",
      "Before signing in, theo.study now shows a front page saying what Theo is, with screenshots of asking a question and reading the Bible, a few example answers anyone can read, and the list of sources in the library. For the owner: choose the examples in Admin › Public links (tick Front page).",
      "Shared answer pages use the same colours as the app, so in dark mode they're charcoal rather than black.",
    ],
  },
  {
    date: "2026-12-06",
    items: [
      "A new book: John Owen's The Doctrine of the Saints' Perseverance (1654), the classic Reformed case that those truly saved will not finally fall away, with the arguments on the other side answered. Questions about assurance or falling from grace can now draw on it.",
      "More room to read: drag the line between the conversation and the side panel to make the panel wider or narrower (double-click the line to go back to the usual width), and the « button beside Theo at the top left folds the sidebar away to a narrow strip of buttons (» brings it back). Your layout is remembered on each computer.",
      "Augustine and the early church: the Confessions, The City of God, On the Trinity, the Enchiridion and his writings on grace and predestination; Athanasius's On the Incarnation and Against the Arians; the creeds and canons of the seven ecumenical councils; and the Apostolic Fathers, Justin Martyr and Irenaeus.",
      "More Reformed and Puritan books: Owen's Pneumatologia (on the Holy Spirit) and Indwelling Sin, Thomas Watson's The Ten Commandments and The Lord's Prayer, The Marrow of Modern Divinity, Flavel's The Method of Grace, Kuyper's The Work of the Holy Spirit, and two volumes of Jonathan Edwards's works (including Original Sin, The End for Which God Created the World and A History of the Work of Redemption).",
      "Also new: Anselm's Cur Deus Homo (why God became man), Westcott on Hebrews, and two Lutheran confessions, Melanchthon's Apology of the Augsburg Confession and Luther's Smalcald Articles, so Lutheran teaching can be given in its own words.",
      "A new book: John Owen's Of Temptation (1658), a short practical work on watching against temptation, beside his Mortification of Sin on the practical shelf.",
      "A new book: John Bunyan's The Pilgrim's Progress (1678–84), both parts, on the practical shelf. Answers about the Christian life can now draw on it, from the Slough of Despond to the Celestial City.",
    ],
  },
  {
    date: "2026-12-05",
    items: [
      "Two new books: John Owen's The Doctrine of Justification by Faith (1677), the classic Reformed treatment of how we are counted righteous, and William Paley's A View of the Evidences of Christianity (1794), the historical case for the Gospels, including the apparent disagreements between them.",
    ],
  },
  {
    date: "2026-12-04",
    items: [
      "Reading a source (a chapter of a confession, a section of a book): links at the foot of the page go to the previous and next chapters and back to the contents, and the path at the top now starts with the work itself.",
    ],
  },
  {
    date: "2026-12-03",
    items: [
      "New books on biblical background: Josephus, Edersheim (The Life and Times of Jesus the Messiah, Jewish Social Life, The Temple) and Ramsay on Paul's travels, plus Smith's Bible Dictionary and Eusebius's Church History. Questions about biblical history, places and customs now draw on them.",
    ],
  },
  {
    date: "2026-12-02",
    items: [
      "Under an answer, \"Create public link\" makes a page anyone can read, to share the conversation so far (or just that answer) with others. Your name isn't shown. Settings › Public links lists the ones you've made, to copy or unpublish.",
      "In the Bible reader, Ask Theo on verses you've chosen now gives a short, simple explanation in a few seconds, drawn from the commentaries. \"Ask Theo in depth\" under it gives the full answer as before. Quick explanations have their own daily allowance, separate from your questions.",
      "In the Bible reader, under a chapter's commentaries, \"AI summary of the commentaries\" gives short, plain study notes drawn from them, like a study Bible's, naming whose point each note is. The first time it takes up to half a minute; after that it's there for everyone.",
      "A new commentary on Isaiah: George Adam Smith's The Book of Isaiah (1888–90), shown in the Bible reader beside the chapters it discusses. He wrote as a critical scholar, taking Isaiah 40–66 as written during the exile.",
      "Your answer settings (the Bible, the shelves you favour, and About you) now belong to your account: they follow you to any device, and someone else signing in on the same computer starts with their own.",
      "You can now create an account yourself from the sign-in page, by answering a question about the church. New accounts get a few free questions straight away, then a daily allowance once approved.",
      "A new About page (in the menu, and on the sign-in page) explains what Theo is and isn't, what it costs to run, and what it keeps.",
      "The daily allowance is now 10 questions.",
      "Read the Bible: a new button under New chat opens the whole Bible to read, scrolling freely from chapter to chapter and book to book. Tap the chapter name at the top to choose a book and chapter (tick Choose a verse too to pick a verse as well), or type a reference such as \"rom 8:28\" (spelling slips like \"jhon 3 16\" are fine), or describe a passage, such as \"the prodigal son\". When it has to guess, it says which passage it chose, with a Not it? link to try again. Tap verses to select them and ask Theo about them. Each chapter lists the commentaries and sermons on it, and the reader keeps your place when you close it and come back.",
      "Choose your Bible preference in Settings › Answers: the King James Version, or the Berean Standard Bible in modern English. Answers quote it when they bring in a verse, and the Bible reader opens in it each time, with a KJV/BSB switch at the top. Quotations from the authors and the confessions stay in the Bible they used.",
      "Where the Berean Standard Bible leaves out a verse that the King James has (such as Acts 8:37), the Bible reader shows it from the King James with a note that the earliest manuscripts lack it.",
    ],
  },
  {
    date: "2026-12-01",
    items: [
      "Fixes: the Vatican Council's decrees are no longer labelled as an Orthodox confession; a list of Bible references across several books (John 15:5; 1 Cor. 6:17) is looked up correctly; and when a book isn't available to you, Theo says so instead of searching for it.",
      "Saved conversations without a title of their own are named from the first question without cutting a word in half, and without openers like \"Briefly:\".",
      "Under each answer, Settings used (closed until you open it) shows the settings it was answered with: who you said you are, your church background and what answers centre on. Saved conversations keep them for each question.",
      "The Formula of Concord (the Lutheran confession) is now split into its articles, so answers can point to the right one, such as its article on the Lord's Supper.",
      "More of the sources listed under an answer open when you click them, and answers no longer begin with a stray title.",
      "More from outside the Reformed tradition: Aquinas's Summa Theologica, Luther's Large Catechism, Wesley's sermons and his notes on the whole Bible, the works of Arminius, and a new Church Fathers shelf starting with Hilary of Poitiers and John of Damascus.",
      "Display and answer preferences are now together under one Settings button, with a new About you section.",
      "Answers adapt to you: in Settings, say who you are (a young person, a student, exploring the faith…) and what answers should lean towards (Reformed theology, your own tradition, or Christianity broadly). It changes the tone and emphasis, not what the sources say.",
      "The Other instructions box is gone; ask for anything special (simpler words, the Greek) in your question instead.",
      "New in the library: Schaff's Creeds of Christendom volumes 2 and 3 (the Catholic, Orthodox, Lutheran and other Protestant confessions in their own words), Watson's Body of Divinity, Owen's Death of Death, Ryle's Holiness, and the commentaries of Jamieson-Fausset-Brown (whole Bible), Barnes (New Testament) and Hodge (Ephesians).",
      "Under each answer you can rate how useful it was, from 1 to 5, and add comments; you'll see what you wrote, and the Feedback dialog lists everything you've sent.",
      "While Theo writes, the page stays put so you can read from the top; a Latest button jumps to the newest text.",
      "A clock runs while Theo works, with how long answers usually take, and each answer says how long it took.",
      "Invitation links are shorter.",
      "The welcome screen suggests different example questions each time, skipping ones you've asked.",
      "On a phone, the side panel no longer leaves an empty space below its sections.",
      "If the connection drops while Theo is answering, it says so plainly; just ask again.",
      "A conversation can't be answered on two of your devices at the same moment, so it can't get muddled.",
    ],
  },
];
