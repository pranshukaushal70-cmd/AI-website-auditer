import { useState, type ReactNode } from "react";

function inline(text: string): ReactNode[] {
  return text.split(/(`[^`]+`|\*\*[^*]+\*\*|_[^_]+_)/g).map((part, index) => {
    if (part.startsWith("`") && part.endsWith("`")) return <code key={index}>{part.slice(1, -1)}</code>;
    if (part.startsWith("**") && part.endsWith("**")) return <strong key={index}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("_") && part.endsWith("_")) return <em key={index}>{part.slice(1, -1)}</em>;
    return part;
  });
}

function highlighted(code: string): ReactNode[] {
  return code.split(/("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\b(?:const|let|function|return|if|else|class|import|from|true|false|null)\b|\b\d+(?:\.\d+)?\b)/g)
    .map((part, index) => {
      const tone = /^['"]/.test(part) ? "syntax-string" : /^(const|let|function|return|if|else|class|import|from|true|false|null)$/.test(part) ? "syntax-keyword" : /^\d/.test(part) ? "syntax-number" : "";
      return tone ? <span key={index} className={tone}>{part}</span> : part;
    });
}

function CodeBlock({ code, language }: { code: string; language: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try { await navigator.clipboard.writeText(code); setCopied(true); window.setTimeout(() => setCopied(false), 1800); }
    catch { setCopied(false); }
  }
  return <div className="markdown-code"><div className="markdown-code-head"><span>{language || "code"}</span><button type="button" onClick={copy}>{copied ? "Copied" : "Copy code"}</button></div>
    <pre><code>{highlighted(code)}</code></pre></div>;
}

/** Text-only Markdown subset: HTML and URLs remain inert text. */
export function SafeMarkdown({ text }: { text: string }) {
  const lines = text.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let index = 0;
  while (index < lines.length) {
    const line = lines[index]!;
    if (line.startsWith("```")) {
      const language = line.slice(3).trim().slice(0, 30);
      const code: string[] = [];
      index++;
      while (index < lines.length && !lines[index]!.startsWith("```")) code.push(lines[index++]!);
      if (index < lines.length) index++;
      blocks.push(<CodeBlock key={blocks.length} code={code.join("\n")} language={language} />);
    } else if (/^\s*[-*] /.test(line)) {
      const items: string[] = [];
      while (index < lines.length && /^\s*[-*] /.test(lines[index]!)) items.push(lines[index++]!.replace(/^\s*[-*] /, ""));
      blocks.push(<ul key={blocks.length}>{items.map((item, i) => <li key={i}>{inline(item)}</li>)}</ul>);
    } else if (line.trim()) {
      const paragraph: string[] = [];
      while (index < lines.length && lines[index]!.trim() && !lines[index]!.startsWith("```") && !/^\s*[-*] /.test(lines[index]!)) paragraph.push(lines[index++]!);
      blocks.push(<p key={blocks.length}>{inline(paragraph.join(" "))}</p>);
    } else index++;
  }
  return <div className="safe-markdown">{blocks}</div>;
}
