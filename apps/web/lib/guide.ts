/** What each part of the workspace is for. The README has the same texts in short. */

export type GuidePart = {
  href: string;
  title: string;
  text: string;
  steps: string[];
  goodFor: string;
};

export const GUIDE: GuidePart[] = [
  {
    href: "/dashboard",
    title: "Dashboard",
    text: "Your starting page. It shows the papers you are reading and the ones you added last.",
    steps: [
      "Open a paper under Continue Reading to go back to where you stopped.",
      "Or choose one of your papers from the list below it.",
    ],
    goodFor: "You read half a paper yesterday and want to go on.",
  },
  {
    href: "/library",
    title: "Research Library",
    text: "All your papers in one place. From here you read them, ask questions, and open their summary, figures and code.",
    steps: [
      "Open a paper and point at a marked word to see its meaning.",
      "Ask a question in the assistant beside the text. The answer links to its sources.",
      "Open Research-to-Code to build a part of the method in PyTorch.",
    ],
    goodFor: "You want to understand a difficult paper, one section at a time.",
  },
  {
    href: "/discover",
    title: "Discover Papers",
    text: "Searches arXiv and OpenAlex for papers that fit your topic.",
    steps: [
      "Describe a topic, for example “agents that use tools”.",
      "Read the short descriptions and open the ones you like.",
      "Press Add to Library to read a paper here. It then also appears on your dashboard.",
      "Press Find related papers to go on from a good result.",
    ],
    goodFor: "You know the topic, but not which papers to read.",
  },
  {
    href: "/compare",
    title: "Compare Papers",
    text: "Puts two to five papers side by side: goal, method, data and results.",
    steps: [
      "Choose the papers and start the comparison.",
      "Ask a question about all of them, or save the report as a PDF.",
    ],
    goodFor: "You want to know how two methods differ.",
  },
  {
    href: "/graph",
    title: "Knowledge Graph",
    text: "A map of the ideas in your papers, and what to learn first.",
    steps: [
      "Click an idea to see its meaning and the papers that use it.",
      "Follow the arrows from the basics to the harder ideas.",
    ],
    goodFor: "A paper uses many new ideas and you need a place to start.",
  },
  {
    href: "/notes",
    title: "My Notes",
    text: "Every note and bookmark that you made while reading.",
    steps: [
      "Select text in a paper and write a note.",
      "Find it here later and jump back to the same place.",
    ],
    goodFor: "You prepare a talk and need your own thoughts again.",
  },
  {
    href: "/settings",
    title: "Settings",
    text: "Your name, your level, light or dark, and what the AI may remember about you.",
    steps: [
      "Choose beginner, intermediate or advanced. New explanations then fit that level.",
      "Allow or stop AI features, and delete what the app remembers.",
    ],
    goodFor: "The explanations are too easy or too hard.",
  },
];
