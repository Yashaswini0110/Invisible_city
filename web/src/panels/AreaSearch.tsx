import { useEffect, useMemo, useRef, useState } from "react";

export type AreaOption = {
  wardNo: number;
  name: string;
};

const MAX_MATCHES = 8;

function normalise(value: string): string {
  return value.toLowerCase().replace(/\s+/g, " ").trim();
}

function highlight(name: string, query: string) {
  const needle = query.trim();
  const index = name.toLowerCase().indexOf(needle.toLowerCase());
  if (!needle || index < 0) {
    return name;
  }
  return (
    <>
      {name.slice(0, index)}
      <mark>{name.slice(index, index + needle.length)}</mark>
      {name.slice(index + needle.length)}
    </>
  );
}

type Props = {
  areas: AreaOption[];
  onPick: (wardNo: number) => void;
};

export function AreaSearch({ areas, onPick }: Props) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);

  const matches = useMemo(() => {
    const needle = normalise(query);
    if (!needle) {
      return [];
    }
    const starts: AreaOption[] = [];
    const contains: AreaOption[] = [];
    for (const area of areas) {
      const name = normalise(area.name);
      if (name.startsWith(needle)) {
        starts.push(area);
      } else if (name.includes(needle)) {
        contains.push(area);
      }
    }
    return [...starts, ...contains].slice(0, MAX_MATCHES);
  }, [areas, query]);

  useEffect(() => {
    setActive(0);
  }, [query]);

  useEffect(() => {
    const onPointer = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    window.addEventListener("pointerdown", onPointer);
    return () => window.removeEventListener("pointerdown", onPointer);
  }, []);

  const choose = (area: AreaOption) => {
    setQuery(area.name);
    setOpen(false);
    onPick(area.wardNo);
  };

  const showList = open && query.trim().length > 0;
  const activeId = showList && matches[active] ? `area-${matches[active].wardNo}` : undefined;

  return (
    <div className="area-search" ref={rootRef}>
      <input
        type="text"
        role="combobox"
        aria-label="Search an area"
        aria-expanded={showList}
        aria-controls="area-list"
        aria-autocomplete="list"
        aria-activedescendant={activeId}
        placeholder="Search an area"
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
        }}
        onFocus={() => {
          if (query.trim()) {
            setOpen(true);
          }
        }}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            setOpen(true);
            setActive((index) => Math.min(index + 1, Math.max(matches.length - 1, 0)));
          } else if (event.key === "ArrowUp") {
            event.preventDefault();
            setActive((index) => Math.max(index - 1, 0));
          } else if (event.key === "Enter") {
            const pick = matches[active] ?? matches[0];
            if (pick) {
              event.preventDefault();
              choose(pick);
            }
          } else if (event.key === "Escape") {
            event.stopPropagation();
            setOpen(false);
          }
        }}
      />
      {showList ? (
        matches.length > 0 ? (
          <ul className="area-list" id="area-list" role="listbox">
            {matches.map((area, index) => (
              <li key={area.wardNo}>
                <button
                  type="button"
                  role="option"
                  id={`area-${area.wardNo}`}
                  aria-label={area.name}
                  aria-selected={index === active}
                  className={index === active ? "on" : undefined}
                  onMouseEnter={() => setActive(index)}
                  onClick={() => choose(area)}
                >
                  {highlight(area.name, query)}
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="area-empty" role="status">
            No area matches.
          </p>
        )
      ) : null}
    </div>
  );
}
