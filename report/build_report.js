// Builds the IEEE-style project report as a .docx.  Usage: node build.js <repo> <out.docx>
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, AlignmentType,
  WidthType, BorderStyle, ShadingType, SectionType, VerticalAlign, LineRuleType,
  HorizontalPositionRelativeFrom, VerticalPositionRelativeFrom, TextWrappingType,
} = require("docx");

const REPO = process.argv[2];
const OUT = process.argv[3];
const FIG = (p) => path.join(REPO, "report", "figures", p);

const FONT = "Times New Roman";
const PAGE = { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1440, left: 900, right: 900 } };
const COL = 5040; // one column: (12240 - 2*900 - 360) / 2

// ---------- inline markup: **bold**, *italic*, `code`
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), font: FONT, ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), font: FONT, bold: true, ...base }));
    else if (t.startsWith("`")) out.push(new TextRun({ text: t.slice(1, -1), font: FONT, ...base }));
    else out.push(new TextRun({ text: t.slice(1, -1), font: FONT, italics: true, ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), font: FONT, ...base }));
  return out;
}

const P = (text, opt = {}) => new Paragraph({
  children: [...(opt.anchor ? [opt.anchor] : []), ...runs(text, { size: 20 })], alignment: AlignmentType.JUSTIFIED,
  indent: opt.noIndent ? undefined : { firstLine: 202 }, spacing: { after: 0, line: 240 }, ...opt.p,
});

let secNo = 0, subNo = 0;
const ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"];
const H1 = (text) => { subNo = 0; return new Paragraph({
  children: [new TextRun({ text: `${ROMAN[secNo++]}. ${text}`, font: FONT, size: 20, smallCaps: true })],
  alignment: AlignmentType.CENTER, spacing: { before: 240, after: 120 }, keepNext: true }); };
const H2 = (text) => new Paragraph({
  children: [new TextRun({ text: `${String.fromCharCode(65 + subNo++)}. ${text}`, font: FONT, size: 20, italics: true })],
  spacing: { before: 140, after: 70 }, keepNext: true });

// ---------- figures
let figNo = 0;
function figure(file, widthPx, caption, { before = 120 } = {}) {
  const buf = fs.readFileSync(FIG(file));
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20); // PNG header
  figNo++;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before, after: 40 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: buf, transformation: { width: widthPx, height: Math.round(widthPx * h / w) },
        altText: { title: `Fig. ${figNo}`, description: caption, name: `fig${figNo}` } })] }),
    new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 140 },
      children: [new TextRun({ text: `Fig. ${figNo}.  `, font: FONT, size: 16 }), ...runs(caption, { size: 16 })] }),
  ];
}

// ---------- tables
let tabNo = 0;
const thin = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
function table(title, header, rows, widths, { align = [], size = 15 } = {}) {
  tabNo++;
  // keepNext on every row but the last keeps a table in one column instead of splitting it
  const cell = (text, i, head, last) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER,
    margins: { top: 25, bottom: 25, left: 60, right: 60 },
    shading: head ? { type: ShadingType.CLEAR, fill: "E7E7E7", color: "auto" } : undefined,
    borders: { top: head ? thin : none, bottom: head ? thin : none, left: none, right: none },
    children: [new Paragraph({ alignment: head ? AlignmentType.CENTER : (align[i] || AlignmentType.LEFT), spacing: { after: 0 }, keepNext: !last,
      children: runs(text, { size, bold: head || undefined }) })],
  });
  const body = rows.map((r, k) => new TableRow({ cantSplit: true, children: r.map((t, i) => {
    const c = cell(t, i, false, k === rows.length - 1);
    if (k === rows.length - 1) c.options = c.options; // keep
    return c; }) }));
  const t = new Table({
    width: { size: widths.reduce((a, b) => a + b, 0), type: WidthType.DXA }, columnWidths: widths,
    alignment: AlignmentType.CENTER,
    borders: { top: thin, bottom: thin, left: none, right: none, insideHorizontal: none, insideVertical: none },
    rows: [new TableRow({ tableHeader: true, cantSplit: true, children: header.map((t, i) => cell(t, i, true)) }), ...body],
  });
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 140, after: 0 }, keepNext: true,
      children: [new TextRun({ text: `TABLE ${ROMAN[tabNo - 1]}`, font: FONT, size: 16 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, keepNext: true,
      children: [new TextRun({ text: title, font: FONT, size: 16, smallCaps: true })] }),
    t,
    new Paragraph({ spacing: { after: 100 }, children: [] }),
  ];
}
const C = AlignmentType.CENTER, R = AlignmentType.RIGHT;

// ================================================================== CONTENT
const titleBlock = [
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 240, line: 250, lineRule: LineRuleType.AUTO },
    children: [new TextRun({ text: "Semantic Digital Library: An OWL Knowledge Graph of Book Editions, Authors and Publishers Linked to Wikidata", font: FONT, size: 44 })] }),
  new Paragraph({ alignment: C, spacing: { after: 60 }, children: [
    new TextRun({ text: "Rabia Yasin", font: FONT, size: 22 }),
    new TextRun({ text: " (Reg No 2024528)", font: FONT, size: 20, italics: true }),
    new TextRun({ text: "          ", font: FONT, size: 22 }),
    new TextRun({ text: "Qurat Ulain Ahmed", font: FONT, size: 22 }),
    new TextRun({ text: " (Reg No 2024526)", font: FONT, size: 20, italics: true }),
  ] }),
  new Paragraph({ alignment: C, spacing: { after: 360 }, children: [new TextRun({
    text: "AI311 Knowledge Representation and Problem Solving, Fall 2026  \u00B7  Instructor: Engr. Aneeqa Ramzan  \u00B7  BS (AI), Section A",
    font: FONT, size: 18, italics: true })] }),
];

const abstract = [
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 100, line: 230 }, children: [
    new TextRun({ text: "Abstract", font: FONT, size: 18, bold: true, italics: true }),
    new TextRun({ text: "\u2014", font: FONT, size: 18, bold: true }),
    ...runs("Bibliographic data is normally published as flat tables in which the relationships between books, authors and publishers are implicit. We have converted 800 cleaned records from the Kaggle Goodreads-books dataset into an OWL 2 knowledge graph of 26,457 triples. The ontology comprises 21 classes, 10 object properties and 11 datatype properties. It satisfies all the modelling rules of the course brief and defines ten classes (e.g. recommended, long and non-English editions) that are never asserted but are inferred by a reasoner. The data has been validated field by field against the source (0 mismatches over 8,800 values), checked for consistency with HermiT in Protégé and in Python, linked to Wikidata via 64 manually verified owl:sameAs links and published in GraphDB with an OWL2-RL SPARQL endpoint. All 12 competency questions (including three federated queries which retrieve citizenship, awards and birth dates from Wikidata) return exactly the independently computed expected answers. A Streamlit application is used to demonstrate the graph as an end-user backend.", { size: 18, bold: true }),
  ] }),
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 }, children: [
    new TextRun({ text: "Index Terms", font: FONT, size: 18, bold: true, italics: true }),
    new TextRun({ text: "—knowledge graph, OWL 2, ontology, reasoning, SPARQL, linked data, digital libraries", font: FONT, size: 18, bold: true }),
  ] }),
];

// Fig. 1 spans both columns. Word cannot float a captioned figure across columns, so the caption is
// drawn into the picture (fig1_with_caption.png, made by make_fig1.py) and the picture floats at the
// top of its page with top-and-bottom wrapping; both columns then flow continuously underneath.
figNo = 1;
const fig1Buf = fs.readFileSync(path.join(__dirname, "fig1_with_caption.png"));
const fig1Run = new ImageRun({ type: "png", data: fig1Buf,
  transformation: { width: 672, height: Math.round(672 * fig1Buf.readUInt32BE(20) / fig1Buf.readUInt32BE(16)) },
  floating: { horizontalPosition: { relative: HorizontalPositionRelativeFrom.MARGIN, offset: 0 },
              verticalPosition: { relative: VerticalPositionRelativeFrom.MARGIN, offset: 0 },
              wrap: { type: TextWrappingType.TOP_AND_BOTTOM }, margins: { bottom: 182880 } },
  altText: { title: "Fig. 1", description: "Conceptual model (T-Box)", name: "fig1" } });

const part1 = [
  ...abstract,
  H1("Introduction"),
  P("Digital libraries are designed to allow readers to discover books. Public book datasets are generally distributed as CSV files: an author is a string in a row, a publisher is another string and there is no indication that two rows have the same author, that an ISBN identifies a single edition, or what makes a book “long” or “recommended”. This knowledge is only contained in the code of the person who is analysing the file."),
  P("Our use case is **semantic book discovery**: the ability to find books by authorship, publisher, language, length and reader reception, and by facts that are not in the dataset at all (e.g. an author’s citizenship or literary awards). We achieve this with a knowledge graph in which RDF represents the entities and their relationships, OWL 2 [2] gives them a formal meaning so that a reasoner can be used for automatic classification and owl:sameAs links to Wikidata [7] allow external facts to be retrieved on demand."),
  P("Our contributions are: (i) an OWL 2 DL ontology which reuses Schema.org [5] and Dublin Core [6] and which satisfies all the rules of the course brief; (ii) a reproducible Python pipeline from CSV to validated RDF; (iii) verified links to Wikidata and a GraphDB SPARQL endpoint; (iv) reasoning in Protégé and Python, including consistency scenarios and a SWRL rule; and (v) twelve competency questions answered by SPARQL and checked against independently computed expected answers."),

  H1("Dataset and Data Preparation"),
  H2("Source and Linked-Data Status"),
  P("We used the *Goodreads-books* (Kaggle, user jealousleopard) [1], a single 1.5MB CSV of 11,123 book records with fields for title, authors, average rating, ISBN-10, ISBN-13, language code, page count, rating and review counts, publication date and publisher. Kaggle lists the licence as CC0 1.0. The catalogues that re-list the dataset describe it only as a CSV [15], [16]; web searches on 8th and 15th December 2026 for an RDF, SPARQL or ontology version found nothing. The related Goodreads graphs that we found were for different datasets distributed as JSON. The dataset was therefore not already linked data."),
  H2("Cleaning and Subset Selection"),
  P("The cleaning script is deterministic (seed 42) and logs every decision (Table I). ISBNs are kept as strings and validated with their check digits; dates are converted to ISO format; numbers are typed; language codes are normalised to ISO 639 (`eng`, `en-US` and `en-GB` all become `en`); and 2,280 publisher spellings are merged into 2,162. Missing or invalid values are never invented: four invalid ISBN-10s were simply blanked out while their editions were retained."),
  ...table("Data preparation counts", ["Step", "Records"], [
    ["Raw rows in books.csv", "11,123"], ["Malformed rows (extra comma) skipped", "\u22124"],
    ["Impossible dates (e.g. 31 Nov.) / bad ISBN-13", "\u22122 / \u22123"], ["Wrong language code, excluded by hand", "\u22121"],
    ["Clean pool", "11,113"], ["Base pool: pages > 0, \u2265 100 ratings, not `mul`", "8,371"],
    ["**Final subset** (pilot: 50)", "**800**"],
  ], [3940, 1100], { align: [undefined, R] }),
  P("The 800 editions were selected for their relevance rather than at random: up to 15 editions for each of 30 well known authors (445), all the verified co-authored editions (6), every non-English edition in the base pool (182 in 13 languages) and a random fill (200). This ensures that we have members for every derived class. A key finding was that the `authors` field contains a mixture of authors and illustrators/translators (e.g. “J.K. Rowling/Mary Grandpré”); 672 secondary contributors were therefore excluded from `schema:author` as a false authorship fact would also make an edition wrongly multi-author."),

  H1("Competency Questions"),
  P("Twelve competency questions (CQs) define what the graph must answer. There are six **local** questions (CQ1 to CQ5, CQ9: editions by author, by publisher and language, authors with several publishers, editions in a date range, top rated editions, editions sharing an author and language); three **reasoning** questions (CQ6 to CQ8: multi-author, long or compact and recommended editions) which can only be answered via inferred classes; and three **federated** questions (CQ10 to CQ12: editions by authors of a given citizenship, awards of our authors, highly rated editions by authors born in a period) which require Wikidata. All twelve and their results are listed in Table V."),

  H1("Conceptual Model and Ontology Design"),
  P("The central class is `lib:BookEdition`, a catalogue entry for one published edition rather than an abstract work: each Goodreads row has its own ISBN, publisher, page count and date, and the dataset contains no reliable work identifier. Fig. 1 shows the conceptual model. Local terms use the namespace `lib:` (http://example.org/library#); `BookEdition`, `Author` and `Publisher` specialise `schema:Book`, `schema:Person` and `schema:Organization`, and titles and provenance reuse Dublin Core terms.", { anchor: fig1Run }),
];

const part2 = [
  P("Two modelling decisions drive the reasoning. **ISBNs are nodes**, not strings: each identifier has a value and a scheme, and `lib:hasISBN13` is both functional and inverse-functional, so two records with the same ISBN-13 are inferred to be the same edition, while one edition with two ISBN-13s is a contradiction. **Ratings are grouped** in a `lib:RatingSummary` node (value, count, reviews), which is itself inverse-functional; HighlyRatedEdition is then defined by a nested restriction, *hasRatingSummary some (ratingValue \u2265 4.0)*."),
  P("The ontology has 11 core and 10 derived classes (Table II). Derived classes are defined only by equivalence axioms: Short (< 200 pages), Medium (200\u2013499) and Long (\u2265 500) use data ranges; HighlyRated (rating \u2265 4.0) and Popular (\u2265 1,000 ratings) use nested restrictions; Compact is their union of Short and Medium; Recommended is the intersection of HighlyRated and Popular; English uses `inLanguage value en`; NonEnglish is the complement of English within BookEdition; and MultiAuthor requires at least two distinct authors. Core classes are pairwise disjoint, as are Short, Medium and Long. The thresholds are project definitions, not publishing standards."),
  ...table("Course-brief rule checklist (all pass)", ["Rule", "Where in the ontology"], [
    ["\u2265 20 classes", "21 local (11 core + 10 derived)"],
    ["Enumeration", "IdentifierScheme \u2261 {ISBN10Scheme, ISBN13Scheme}"],
    ["Cardinality", "MultiAuthor \u2261 BookEdition \u2293 \u2265 2 author.Author"],
    ["Range restriction", "BookEdition \u2291 \u2200author.Author \u2293 \u2200publisher.Publisher"],
    ["Union / intersection", "Compact \u2261 Short \u2294 Medium; Recommended \u2261 HighlyRated \u2293 Popular"],
    ["Complement", "NonEnglish \u2261 BookEdition \u2293 \u00ACEnglish"],
    ["\u2265 7 object properties", "10, all with domain and range"],
    ["Functional / inverse-functional", "hasISBN13, hasRatingSummary (both); inLanguage, hasScheme (F)"],
    ["\u2265 7 datatype properties", "11 (title, pages, date, rating value/count, \u2026)"],
  ], [1500, 3540]),
  P("Because OWL makes the **open-world assumption** and has no unique-name assumption, two author IRIs might denote the same person, and a French edition is not automatically \u201Cnot English\u201D. We therefore declare the 14 languages and each set of co-authors `owl:AllDifferent` and make `schema:inLanguage` functional; without these axioms MultiAuthorEdition and NonEnglishEdition would stay empty, which we demonstrate in Section VII. Dates use `xsd:dateTime` at midnight because `xsd:date` is not in the OWL 2 datatype map and HermiT rejects it."),

  H1("Graph Generation and Validation"),
  H2("Validation in Prot\u00E9g\u00E9"),
  P("The ontology is generated by a script so that its IRIs match the conversion code exactly, and then opened in Prot\u00E9g\u00E9 [12]. A separate file of 39 hand-annotated individuals (eight real editions with their authors, publishers, languages, ISBN and rating nodes) is asserted only as `BookEdition`; HermiT [8] classifies each into three to seven derived classes. A hypothetical duplicate catalogue record sharing the ISBN-13 of *1984* is inferred to be the same individual, and a file giving one edition two ISBN-13s is reported inconsistent. Fig. 2 shows Prot\u00E9g\u00E9\u2019s justification for one inference."),
  ...figure("protege/protege_explanation_multiauthor.png", 300,
    "Prot\u00E9g\u00E9 explanation of why *Good Omens* is a MultiAuthorEdition: two asserted authors, the AllDifferent axiom over the authors, and the cardinality definition."),
  H2("Generation in Python"),
  P("`02_convert_to_rdf.py` maps each CSV row with RDFLib [10] to one edition and its linked nodes (Table III), using typed literals throughout. Following the brief, it was first run on a 50-row pilot (1,848 triples) and then on all 800 rows: 26,457 triples describing 800 editions, 286 verified authors, 300 publishers, 14 languages, 1,600 ISBN nodes and 800 rating summaries."),
  ...table("URI scheme (base http://example.org/library/)", ["Entity", "Pattern", "Example"], [
    ["Edition", "edition/{bookID}", "edition/1"], ["Rating", "edition/{bookID}/rating", "edition/1/rating"],
    ["Author", "author/{slug}", "author/j-k-rowling"], ["Publisher", "publisher/{slug}", "publisher/scholastic"],
    ["Language", "language/{ISO code}", "language/en"], ["ISBN", "isbn13/{value}", "isbn13/9780439785969"],
  ], [900, 1900, 2240]),
  P("A separate validation script reads every row back out of the RDF with SPARQL and compares 11 fields with the CSV: **0 mismatches over 8,800 values**. It also checks that every class and property used is declared in the ontology, prints five editions for manual spot-checking, and runs HermiT over the ontology plus all 800 editions: the graph is consistent, and each derived class has exactly the members the CSV predicts. Slugs fold accents (Garc\u00EDa becomes garcia); the one publisher written only in Japanese script is percent-encoded rather than given an invented romanisation."),

  H1("Linking and Publishing"),
  H2("Links to Wikidata"),
  P("We linked the 50 authors with the most editions, including all co-authors. For each, the script retrieved Wikidata people whose label or alias is exactly the author\u2019s name, kept only writers, and ranked candidates by how many of *our own* book titles Wikidata lists under them (144 candidates examined). Every suggestion was then checked by a team member and recorded in a CSV with a `checked_by` column; only checked rows become links, since a wrong owl:sameAs merges two different people. The 14 languages were matched by exact ISO 639 code. The result is 64 owl:sameAs links (50 authors, 14 languages), for example *author/j-k-rowling owl:sameAs wd:Q34660*."),
  H2("Publishing in GraphDB"),
  P("The graph is published in GraphDB 12 Free [11], in a repository with the OWL2-RL ruleset and owl:sameAs reasoning enabled. Ontology, data and links are loaded into separate named graphs, giving a SPARQL endpoint at http://localhost:7200/repositories/semantic-library with 26,917 explicit and 52,165 inferred statements. OWL2-RL is a rule-based profile [3] and cannot evaluate data ranges, minimum cardinality or class complements, so on its own it infers only some classes (e.g. 800 `schema:Book` members and 618 English editions). We therefore run HermiT over the editions in eight independent batches of 100 (about one minute, against 33 minutes for one run) and load the 5,057 inferred triples as a further named graph. This is sound because OWL is monotonic and each edition is classified from its own facts, and complete because all ten class sizes equal the CSV predictions. Federated queries required GraphDB to send a descriptive HTTP User-Agent, which Wikidata now enforces [17]."),

  H1("Reasoning and Query Validation"),
  H2("Reasoning in Python"),
  P("`05_reasoning.py` uses Owlready2 [9] with HermiT over all 800 editions. No edition is asserted in any derived class, yet HermiT adds 3,454 class memberships (Fig. 3); for example, the 652-page *Half-Blood Prince* (4.57 stars, 2.1 M ratings) becomes Long, HighlyRated, Popular, Recommended and English, while *Anna Karenina* (4.05 stars, 474 ratings) is HighlyRated but not Recommended. Table IV lists the reasoning scenarios, all of which pass. As a bonus, we added the SWRL [14] rule"),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 60 },
    children: runs("*HighlyRatedEdition(?e) \u2227 author(?e, ?a) \u2192 AcclaimedAuthor(?a)*", { size: 20 }) }),
  P("which builds on an inferred class and classifies 144 of the 286 authors as acclaimed, matching the CSV.", { noIndent: true }),
];

const part3 = [
  ...table("Reasoning scenarios", ["#", "Scenario", "Result"], [
    ["S1", "Only \u201C650 pages\u201D asserted", "LongEdition inferred"],
    ["S2", "4.3\u2605 with 5,000 vs 500 ratings", "Recommended vs only HighlyRated"],
    ["S3", "Record without pages shares an ISBN-13", "Same edition, so LongEdition"],
    ["S4", "French edition, two authors, no AllDifferent", "No class (open world); classes appear with AllDifferent"],
    ["S5", "ISBN-13 of edition/5 copied to edition/13", "Inconsistent; culprits edition/5, 13 found"],
    ["S6", "6-page edition asserted LongEdition", "Inconsistent (Short \u2293 Long = \u2205)"],
  ], [420, 2520, 2100]),
  ...figure("charts/3_inferred_class_sizes.png", 330,
    "Members of each derived class after reasoning. In the converted data (books.ttl) every count is 0; all memberships were inferred."),
  H2("SPARQL Competency Questions"),
  P("Each CQ is a saved query file run on the GraphDB endpoint from Python with SPARQLWrapper (CQ1\u2013CQ9 also with RDFLib). Before running, the expected answer was computed independently: from the CSV with pandas for CQ1\u2013CQ9, and by querying Wikidata directly by QID for CQ10\u2013CQ12. A CQ passes only if the complete set of answers is equal, not just the count. All 12 pass (Table V). Switching GraphDB\u2019s *Include inferred* option off and on shows rule-based inference at work, e.g. `schema:Book` grows from 0 to 800 members and `lib:authoredEdition` (the inverse of `schema:author`) from 0 to 336 subjects."),
  ...table("Competency question results on GraphDB", ["CQ", "Question (parameter)", "Type", "Expected = actual"], [
    ["1", "Editions of an author (J.K. Rowling)", "Local", "17"],
    ["2", "Publisher and language (Gallimard, French)", "Local", "11"],
    ["3", "Authors with > 1 publisher", "Local", "58"],
    ["4", "Published in a date range (2000)", "Local", "31"],
    ["5", "Top-10 rated with \u2265 1,000 ratings", "Local", "10 (ordered)"],
    ["6", "\u2265 2 verified authors", "Reasoning", "6"],
    ["7", "Long or compact editions", "Reasoning", "151 / 649"],
    ["8", "Recommended editions", "Reasoning", "276"],
    ["9", "Same author and language as edition/1", "Local", "10"],
    ["10", "Authors with UK citizenship", "Federated", "169 (11 authors)"],
    ["11", "Authors\u2019 awards", "Federated", "38 authors, 394 awards"],
    ["12", "Highly rated, author born 1900\u20131950", "Fed. + reas.", "112 (22 authors)"],
  ], [380, 2560, 900, 1200], { align: [C, undefined, undefined, R], size: 14 }),
  P("Federated queries use a subquery that first selects our 50 verified Wikidata IRIs locally and sends only those to Wikidata, then joins the editions back. This cut CQ11 from a 60 s timeout to about 5 s. Their expected answers depend on live Wikidata and were computed at the same time as the query run (22 December 2026)."),

  H1("Visualization and Application"),
  P("The ontology is visualised with generated diagrams (Fig. 1), Prot\u00E9g\u00E9\u2019s inferred hierarchy and OntoGraf. The data is explored in GraphDB\u2019s Visual graph (Fig. 4), where a linked author appears under both our IRI and the Wikidata IRI because of owl:sameAs. Charts computed by SPARQL show the language distribution (English 618, Spanish 91, French 48) and average rating per publisher."),
  ...figure("graphdb/phase4_graph_good_omens.png", 330,
    "GraphDB Visual graph of *Good Omens*: two authors, publisher, language, ISBN and rating nodes, and its classes."),
  P("As a bonus, a Streamlit application uses the graph as its only back end (Fig. 5). Every screen is a SPARQL query: search with filters on inferred classes; an edition view separating asserted classes, classes inferred by HermiT (with the reason) and classes inferred by GraphDB; author pages with live Wikidata facts and the SWRL badge; and a page that runs the 12 CQs. It falls back to local RDFLib files when GraphDB is not running."),
  ...figure("app/app_1_Edition.png", 330,
    "Streamlit application: asserted versus inferred classes of one edition, each inferred class with the reason for it."),

  H1("Reflection"),
  P("The knowledge graph answers questions the CSV could not. The CSV has no notion of a recommended or non-English edition; in the graph these are definitions that the reasoner applies to every edition, so a query asks for a class instead of re-implementing thresholds. The CSV cannot say who wrote a book as opposed to who illustrated it, or that two records describe one edition; the graph can, and rejects contradictions automatically. Most strikingly, the CSV contains no citizenship, awards or birth dates, yet CQ10\u2013CQ12 answer questions about them through 64 verified links: this is the added value of linked data."),
  P("We also learnt the limits of each tool. The open-world assumption made two classes empty until we stated what is distinct. OWL2-RL in GraphDB scales but is weaker than OWL 2 DL, so HermiT\u2019s results must be regenerated whenever the data changes. Federation depends on a remote service that changes, rate-limits and enforces policies. Limitations remain: only 50 of 286 authors are linked; 12 audiobook editions with page counts of 2\u201316 are classified as short, which we report rather than hide; and the class thresholds are our own definitions."),

  H1("Conclusion"),
  P("We turned a flat Goodreads CSV into a validated, reasoned and linked OWL knowledge graph published through a SPARQL endpoint. Every course rule is met, every converted value matches its source, the reasoner classifies all 800 editions consistently, and all 12 competency questions return exactly their independently computed answers. Future work would link the remaining authors, add work-level entities that group editions, and enrich `Country` and `LiteraryAward` from Wikidata as local data."),
];

const REFS = [
  "Soumik (jealousleopard), \u201CGoodreads-books,\u201D Kaggle. [Online]. Available: https://www.kaggle.com/datasets/jealousleopard/goodreadsbooks (accessed Dec. 18, 2026).",
  "W3C OWL Working Group, \u201COWL 2 Web Ontology Language Document Overview (Second Edition),\u201D W3C Recommendation, Dec. 2012.",
  "B. Motik et al., \u201COWL 2 Web Ontology Language Profiles (Second Edition),\u201D W3C Recommendation, Dec. 2012.",
  "S. Harris and A. Seaborne, \u201CSPARQL 1.1 Query Language,\u201D W3C Recommendation, Mar. 2013.",
  "Schema.org, \u201CBook.\u201D [Online]. Available: https://schema.org/Book",
  "DCMI, \u201CDCMI Metadata Terms.\u201D [Online]. Available: https://www.dublincore.org/specifications/dublin-core/dcmi-terms/",
  "D. Vrande\u010Di\u0107 and M. Kr\u00F6tzsch, \u201CWikidata: A free collaborative knowledgebase,\u201D *Commun. ACM*, vol. 57, no. 10, pp. 78\u201385, 2014.",
  "B. Glimm, I. Horrocks, B. Motik, G. Stoilos, and Z. Wang, \u201CHermiT: An OWL 2 reasoner,\u201D *J. Autom. Reasoning*, vol. 53, no. 3, pp. 245\u2013269, 2014.",
  "J.-B. Lamy, \u201COwlready: Ontology-oriented programming in Python with automatic classification and high level constructs for biomedical ontologies,\u201D *Artif. Intell. Med.*, vol. 80, pp. 11\u201328, 2017.",
  "RDFLib contributors, \u201CRDFLib documentation.\u201D [Online]. Available: https://rdflib.readthedocs.io",
  "Ontotext, \u201CGraphDB documentation.\u201D [Online]. Available: https://graphdb.ontotext.com/documentation/",
  "M. A. Musen, \u201CThe Prot\u00E9g\u00E9 project: A look back and a look forward,\u201D *AI Matters*, vol. 1, no. 4, pp. 4\u201312, 2015.",
  "T. Berners-Lee, \u201CLinked Data,\u201D W3C Design Issues, 2006. [Online]. Available: https://www.w3.org/DesignIssues/LinkedData.html",
  "I. Horrocks et al., \u201CSWRL: A Semantic Web Rule Language combining OWL and RuleML,\u201D W3C Member Submission, May 2004.",
  "openBIGdata, \u201CGoodreads-books.\u201D [Online]. Available: https://openbigdata.org/resource/goodreads-books/",
  "BERD@NFDI, \u201CGoodreads-books, version 2.\u201D [Online]. Available: https://berd-platform.de/records/0hx2x-6ca02",
  "Wikimedia Foundation, \u201CUser-Agent policy.\u201D [Online]. Available: https://meta.wikimedia.org/wiki/User-Agent_policy",
];
const references = [
  new Paragraph({ alignment: C, spacing: { before: 200, after: 100 }, keepNext: true,
    children: [new TextRun({ text: "References", font: FONT, size: 20, smallCaps: true })] }),
  ...REFS.map((r, i) => new Paragraph({ alignment: AlignmentType.LEFT, spacing: { after: 30 },
    indent: { left: 360, hanging: 360 }, children: [new TextRun({ text: `[${i + 1}]\t`, font: FONT, size: 16 }), ...runs(r, { size: 16 })],
    tabStops: [{ type: "left", position: 360 }] })),
];

// ================================================================== DOCUMENT
const twoCol = { type: SectionType.CONTINUOUS, column: { count: 2, space: 360 }, page: PAGE };
const doc = new Document({
  creator: "Rabia Yasin, Qurat Ulain Ahmed",
  title: "Semantic Digital Library: An OWL Knowledge Graph of Book Editions, Authors and Publishers Linked to Wikidata",
  styles: { default: { document: { run: { font: FONT, size: 20 } } } },
  sections: [
    { properties: { page: PAGE }, children: titleBlock },
    { properties: twoCol, children: [...part1, ...part2, ...part3, ...references] },
  ],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(OUT, b); console.log("wrote", OUT); });
