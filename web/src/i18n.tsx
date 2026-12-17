import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type Language = "en" | "bn";

const en: Record<string, string> = {
  "nav.studio": "Studio",
  "nav.history": "History",
  "nav.github": "GitHub",
  "theme.toggle": "Toggle colour theme",
  "lang.label": "Interface language",
  "upload.badge": "LOCAL · PRIVATE · FAST",
  "upload.title": "Subtitles, without the round trip.",
  "upload.subtitle":
    "Drop in a video or audio file. Whisper runs on your machine — nothing is uploaded to a third party.",
  "upload.drop": "Drop your media here",
  "upload.browse": "or browse files",
  "upload.hint": "Keyboard: press Enter or Space to choose a file",
  "upload.accepted": "MP4 · MKV · MOV · WEBM · MP3 · WAV · M4A",
  "upload.generate": "Generate subtitles",
  "upload.generating": "Starting…",
  "upload.settings": "Advanced settings",
  "upload.settingsHint": "Fine-tune the model, language and output formats.",
  "upload.model": "Model",
  "upload.language": "Language",
  "upload.task": "Task",
  "upload.transcribe": "Transcribe",
  "upload.translateTask": "Translate to English",
  "upload.target": "Translate cues to",
  "upload.targetHint": "e.g. bn, hi, en — needs the translate extra",
  "upload.vad": "Voice activity detection",
  "upload.prompt": "Initial prompt",
  "upload.promptPlaceholder": "Names or terminology the model should know…",
  "upload.formats": "Output formats",
  "upload.burn": "Burn subtitles into the video",
  "upload.burnHint": "Video only · needs ffmpeg",
  "upload.fontSize": "Burn-in font size",
  "upload.outputDir": "Output folder (optional)",
  "upload.outputHint": "Relative folder inside the job, e.g. subs",
  "editor.zip": "Download all (ZIP)",
  "editor.burned": "Burned video",
  "guide.title": "Guide — what each control does",
  "guide.text": "Upload a file, pick a model (tiny/base are fast, small is balanced, medium/large-v3 are most accurate), set the language to auto or an ISO code, then generate. Advanced settings add translation, VAD, an initial prompt, burn-in and a relative output folder.",
  "examples.title": "Examples — recipes to try",
  "examples.text": "Bengali subtitles: Translate cues to bn · Web player: tick srt + vtt · Plain transcript: tick txt only · Hard-coded subtitles: turn on Burn · Faster draft: model tiny, formats txt.",
  "upload.error": "Could not start the job",
  "upload.info": "Ready",
  "upload.fileSelected": "Selected",
  "processing.title": "Crafting your subtitles",
  "processing.subtitle": "Cues appear live as the model produces them.",
  "processing.elapsed": "Elapsed",
  "processing.eta": "ETA",
  "processing.cues": "cues",
  "processing.streaming": "Streaming transcript",
  "processing.waiting": "Waiting for the first cue…",
  "processing.error": "Something went wrong",
  "processing.back": "New job",
  "processing.openEditor": "Open editor",
  "editor.title": "Subtitle editor",
  "editor.subtitle": "Click a line to seek. Edit text and timings, then export.",
  "editor.text": "Text",
  "editor.start": "In",
  "editor.end": "Out",
  "editor.export": "Export edited file",
  "editor.download": "Original files",
  "editor.timeline": "Timeline",
  "editor.cue": "Cue",
  "editor.empty": "No cues to edit yet.",
  "editor.back": "Back to studio",
  "editor.saved": "Edits are kept in this session",
  "editor.restore": "Restore original cues",
  "history.title": "Recent jobs",
  "history.subtitle": "Your local history — nothing leaves this browser.",
  "history.empty": "No jobs yet. Generate your first set of subtitles.",
  "history.expired": "That job has expired and was removed from history.",
  "history.open": "Open",
  "history.delete": "Remove",
  "history.cues": "cues",
  "common.cancel": "Cancel",
  "common.retry": "Try again",
  "common.loading": "Loading…",
  "common.private": "Processed locally",
  "common.publicWarning": "This link is public — anyone with the URL can upload files.",
};

const bn: Record<string, string> = {
  "nav.studio": "স্টুডিও",
  "nav.history": "ইতিহাস",
  "nav.github": "গিটহাব",
  "theme.toggle": "রঙের থিম বদলাও",
  "lang.label": "ইন্টারফেস ভাষা",
  "upload.badge": "লোকাল · ব্যক্তিগত · দ্রুত",
  "upload.title": "সাবটাইটেল, কোনো রাউন্ড ট্রিপ ছাড়াই।",
  "upload.subtitle":
    "ভিডিও বা অডিও ফাইল রাখো। Whisper তোমার মেশিনেই চলে — কিছু তৃতীয় পক্ষের কাছে যায় না।",
  "upload.drop": "ফাইল এখানে রাখো",
  "upload.browse": "অথবা ফাইল বাছাই করো",
  "upload.hint": "কীবোর্ড: ফাইল বাছাই করতে Enter বা Space চাপো",
  "upload.accepted": "MP4 · MKV · MOV · WEBM · MP3 · WAV · M4A",
  "upload.generate": "সাবটাইটেল তৈরি করো",
  "upload.generating": "শুরু হচ্ছে…",
  "upload.settings": "উন্নত সেটিংস",
  "upload.settingsHint": "মডেল, ভাষা ও আউটপুট ফরম্যাট ঠিক করো।",
  "upload.model": "মডেল",
  "upload.language": "ভাষা",
  "upload.task": "কাজ",
  "upload.transcribe": "লিখে নাও",
  "upload.translateTask": "ইংরেজিতে অনুবাদ",
  "upload.target": "কুইস অনুবাদ করো",
  "upload.targetHint": "যেমন bn, hi, en — translate extra দরকার",
  "upload.vad": "ভয়েস অ্যাক্টিভিটি ডিটেকশন",
  "upload.prompt": "প্রারম্ভিক প্রম্পট",
  "upload.promptPlaceholder": "মডেলের জানা উচিত এমন নাম বা পরিভাষা…",
  "upload.formats": "আউটপুট ফরম্যাট",
  "upload.burn": "ভিডিওতে সাবটাইটেল বার্ন করো",
  "upload.burnHint": "শুধু ভিডিও · ffmpeg দরকার",
  "upload.fontSize": "বার্ন ফন্ট সাইজ",
  "upload.outputDir": "আউটপুট ফোল্ডার (ঐচ্ছিক)",
  "upload.outputHint": "জবের ভেতরের রিলেটিভ ফোল্ডার, যেমন subs",
  "editor.zip": "সব ডাউনলোড (ZIP)",
  "editor.burned": "বার্ন করা ভিডিও",
  "guide.title": "গাইড — প্রতিটি কন্ট্রোলের কাজ",
  "guide.text": "ফাইল আপলোড করো, মডেল বাছো (tiny/base দ্রুত, small সুষম, medium/large-v3 সবচেয়ে নিখুঁত), ভাষা auto বা ISO কোড দাও, তারপর তৈরি করো। উন্নত সেটিংসে অনুবাদ, VAD, প্রারম্ভিক প্রম্পট, বার্ন ও রিলেটিভ আউটপুট ফোল্ডার আছে।",
  "examples.title": "উদাহরণ — চেষ্টা করার রেসিপি",
  "examples.text": "বাংলা সাবটাইটেল: Translate cues to bn · ওয়েব প্লেয়ার: srt + vtt টিক করো · প্লেইন ট্রান্সক্রিপ্ট: শুধু txt · হার্ডকোডেড: Burn চালু করো · দ্রুত খসড়া: মডেল tiny, ফরম্যাট txt।",
  "upload.error": "কাজটি শুরু করা যায়নি",
  "upload.info": "প্রস্তুত",
  "upload.fileSelected": "নির্বাচিত",
  "processing.title": "সাবটাইটেল তৈরি হচ্ছে",
  "processing.subtitle": "মডেল যখনই লাইন তৈরি করবে, দেখা যাবে।",
  "processing.elapsed": "অতিবাহিত",
  "processing.eta": "বাকি সময়",
  "processing.cues": "লাইন",
  "processing.streaming": "লাইভ ট্রান্সক্রিপ্ট",
  "processing.waiting": "প্রথম লাইনের অপেক্ষায়…",
  "processing.error": "কিছু একটা ভুল হয়েছে",
  "processing.back": "নতুন কাজ",
  "processing.openEditor": "এডিটরে খোলো",
  "editor.title": "সাবটাইটেল এডিটর",
  "editor.subtitle": "লাইনে ক্লিক করে ওই সময়ে যাও। টেক্সট ও সময় বদলে এক্সপোর্ট করো।",
  "editor.text": "টেক্সট",
  "editor.start": "শুরু",
  "editor.end": "শেষ",
  "editor.export": "সম্পাদিত ফাইল",
  "editor.download": "মূল ফাইল",
  "editor.timeline": "টাইমলাইন",
  "editor.cue": "লাইন",
  "editor.empty": "এডিট করার মতো লাইন নেই।",
  "editor.back": "স্টুডিওতে ফিরো",
  "editor.saved": "সম্পাদনা এই সেশনে রাখা হয়েছে",
  "editor.restore": "মূল লাইন ফিরিয়ে আনো",
  "history.title": "সাম্প্রতিক কাজ",
  "history.subtitle": "তোমার লোকাল ইতিহাস — কিছু ব্রাউজারের বাইরে যায় না।",
  "history.empty": "এখনো কোনো কাজ নেই। প্রথম সাবটাইটেল তৈরি করো।",
  "history.expired": "এই কাজের সময় শেষ হয়ে গেছে — ইতিহাস থেকে সরানো হলো।",
  "history.open": "খোলো",
  "history.delete": "মুছো",
  "history.cues": "লাইন",
  "common.cancel": "বাতিল",
  "common.retry": "আবার চেষ্টা করো",
  "common.loading": "লোড হচ্ছে…",
  "common.private": "লোকালভাবে প্রক্রিয়া",
  "common.publicWarning": "এই লিংক পাবলিক — যার কাছে URL আছে সে ফাইল আপলোড করতে পারে।",
};

const dictionaries: Record<Language, Record<string, string>> = { en, bn };

interface I18nValue {
  lang: Language;
  setLang: (lang: Language) => void;
  t: (key: string) => string;
}

const I18nContext = createContext<I18nValue>({
  lang: "en",
  setLang: () => undefined,
  t: (key) => key,
});

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Language>(() => {
    const saved = localStorage.getItem("nexsub.lang");
    return saved === "bn" ? "bn" : "en";
  });

  useEffect(() => {
    localStorage.setItem("nexsub.lang", lang);
    document.documentElement.lang = lang;
  }, [lang]);

  const value = useMemo<I18nValue>(
    () => ({
      lang,
      setLang,
      t: (key: string) => dictionaries[lang][key] ?? en[key] ?? key,
    }),
    [lang],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export const useI18n = () => useContext(I18nContext);
