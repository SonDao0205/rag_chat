import type { ReactNode } from "react";
import type { Citation } from "./api";

// Trình dựng markdown tối giản, chỉ sinh phần tử React nên mọi chữ đều được
// escape. Hỗ trợ đoạn, tiêu đề, danh sách, khối mã, **đậm**, *nghiêng*, `mã`
// và dấu [n] trỏ tới nguồn trích dẫn thứ n (chỉ thành nút khi nguồn còn mở được).
export interface MarkdownProps {
  text: string;
  citations: Citation[];
  // Gọi khi người dùng bấm dấu [n] hợp lệ.
  onCitationClick: (index: number) => void;
}

const INLINE = /\*\*(.+?)\*\*|`([^`]+)`|\[(\d+)\]|\*([^*\s][^*]*?)\*/g;

function renderInline(text: string, props: MarkdownProps, keyPrefix: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  let last = 0;
  let index = 0;
  for (const match of text.matchAll(INLINE)) {
    const start = match.index;
    if (start > last) {
      nodes.push(text.slice(last, start));
    }
    const key = keyPrefix + "-" + index++;
    if (match[1] !== undefined) {
      nodes.push(<strong key={key}>{match[1]}</strong>);
    } else if (match[2] !== undefined) {
      nodes.push(
        <code key={key} className="font-mono text-mono-md bg-light-surface-container px-1 rounded">
          {match[2]}
        </code>,
      );
    } else if (match[3] !== undefined) {
      const n = Number(match[3]);
      if (props.citations[n - 1]?.file_url !== undefined) {
        nodes.push(
          <sup key={key}>
            <button
              type="button"
              aria-label={"Nguồn " + n}
              onClick={() => props.onCitationClick(n)}
              className="text-light-tertiary font-label hover:underline px-0.5"
            >
              {"[" + n + "]"}
            </button>
          </sup>,
        );
      } else {
        nodes.push(match[0]);
      }
    } else if (match[4] !== undefined) {
      nodes.push(<em key={key}>{match[4]}</em>);
    }
    last = start + match[0].length;
  }
  if (last < text.length) {
    nodes.push(text.slice(last));
  }
  return nodes;
}

const BULLET = /^\s*[-*•]\s+(.*)$/;
const ORDERED = /^\s*\d+[.)]\s+(.*)$/;
const HEADING = /^\s*#{1,6}\s+(.*)$/;
const FENCE = /^\s*```/;

export function Markdown(props: MarkdownProps) {
  const lines = props.text.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let paragraph: string[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;

  const flushParagraph = () => {
    if (paragraph.length === 0) {
      return;
    }
    const key = "p" + blocks.length;
    const parts: ReactNode[] = [];
    paragraph.forEach((line, i) => {
      if (i > 0) {
        parts.push(<br key={key + "-br" + i} />);
      }
      parts.push(...renderInline(line, props, key + "-" + i));
    });
    blocks.push(<p key={key}>{parts}</p>);
    paragraph = [];
  };
  const flushList = () => {
    if (list === null) {
      return;
    }
    const key = "l" + blocks.length;
    const items = list.items.map((item, i) => <li key={key + "-" + i}>{renderInline(item, props, key + "-" + i)}</li>);
    blocks.push(
      list.ordered ? (
        <ol key={key} className="list-decimal pl-6 flex flex-col gap-gutter-xs">
          {items}
        </ol>
      ) : (
        <ul key={key} className="list-disc pl-6 flex flex-col gap-gutter-xs">
          {items}
        </ul>
      ),
    );
    list = null;
  };

  let i = 0;
  while (i < lines.length) {
    const line = lines[i] ?? "";
    if (FENCE.test(line)) {
      flushParagraph();
      flushList();
      const code: string[] = [];
      i++;
      while (i < lines.length && !FENCE.test(lines[i] ?? "")) {
        code.push(lines[i] ?? "");
        i++;
      }
      blocks.push(
        <pre key={"c" + blocks.length} className="font-mono text-mono-md bg-light-surface-container rounded p-gutter-sm overflow-x-auto">
          {code.join("\n")}
        </pre>,
      );
      i++;
      continue;
    }
    const heading = HEADING.exec(line);
    const bullet = BULLET.exec(line);
    const ordered = ORDERED.exec(line);
    if (line.trim() === "") {
      flushParagraph();
      flushList();
    } else if (heading !== null) {
      flushParagraph();
      flushList();
      const key = "h" + blocks.length;
      blocks.push(
        <p key={key} className="font-semibold">
          {renderInline(heading[1] ?? "", props, key)}
        </p>,
      );
    } else if (bullet !== null || ordered !== null) {
      flushParagraph();
      const isOrdered = ordered !== null && bullet === null;
      if (list !== null && list.ordered !== isOrdered) {
        flushList();
      }
      list ??= { ordered: isOrdered, items: [] };
      list.items.push((bullet ?? ordered)?.[1] ?? "");
    } else {
      flushList();
      paragraph.push(line);
    }
    i++;
  }
  flushParagraph();
  flushList();
  return <div className="flex flex-col gap-gutter-sm font-body text-body-md text-light-on-surface">{blocks}</div>;
}
