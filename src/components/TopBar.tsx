import { Play } from 'lucide-react';
import type { StudioView } from '../types/studio';

interface TopBarProps {
  activeView: StudioView;
  onSelectView: (view: StudioView) => void;
  onOpenPreview: () => void;
}

const NAV_ITEMS: { id: StudioView; label: string }[] = [
  { id: 'studio', label: 'Studio' },
  { id: 'builder', label: 'Builder' },
  { id: 'rooms', label: 'Rooms' },
  { id: 'script', label: 'Script' },
  { id: 'export', label: 'Export' },
];

export function TopBar({ activeView, onSelectView, onOpenPreview }: TopBarProps) {
  return (
    <header className="shrink-0 border-b border-[var(--color-hairline)] bg-[var(--color-surface)]">
      <div className="px-4 sm:px-5 h-12 md:h-14 flex items-center justify-between gap-4 md:gap-8">
        {/* Zone 1: Single text element wordmark */}
        <button
          type="button"
          onClick={() => onSelectView('studio')}
          className="font-display text-base sm:text-lg font-bold tracking-tight text-[var(--color-ink)] whitespace-nowrap shrink-0 focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-accent)] rounded"
        >
          FrameStage
        </button>

        {/* Zone 2 (md+): Single-line centered text nav links */}
        <nav
          aria-label="Primary workspace navigation"
          className="hidden md:flex items-center gap-6"
        >
          {NAV_ITEMS.map((item) => {
            const active = activeView === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectView(item.id)}
                aria-current={active ? 'page' : undefined}
                className={`relative py-1.5 text-sm font-medium whitespace-nowrap shrink-0 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-accent)] rounded ${
                  active
                    ? 'text-[var(--color-ink)]'
                    : 'text-[var(--color-ink-muted)] hover:text-[var(--color-ink)]'
                }`}
              >
                {item.label}
                {active && (
                  <span
                    aria-hidden="true"
                    className="absolute inset-x-0 -bottom-[15px] h-[2px] bg-[var(--color-accent)]"
                  />
                )}
              </button>
            );
          })}
        </nav>

        {/* Zone 3: Single primary action button */}
        <div className="shrink-0">
          <button
            type="button"
            onClick={onOpenPreview}
            className="inline-flex items-center gap-1.5 sm:gap-2 px-3 sm:px-4 py-1.5 sm:py-2 text-xs font-semibold rounded-md bg-[var(--color-accent)] text-[var(--color-accent-ink)] hover:bg-[var(--color-accent-hover)] transition-colors whitespace-nowrap shrink-0 focus:outline-none focus-visible:ring-2 focus-visible:ring-white/60"
          >
            <Play className="w-3.5 h-3.5 fill-current" aria-hidden="true" />
            Play Preview
          </button>
        </div>
      </div>

      {/* Mobile Nav Row (< md): All 5 links evenly visible on one crisp line */}
      <nav
        aria-label="Mobile workspace navigation"
        className="md:hidden grid grid-cols-5 border-t border-[var(--color-hairline)] px-1"
      >
        {NAV_ITEMS.map((item) => {
          const active = activeView === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelectView(item.id)}
              aria-current={active ? 'page' : undefined}
              className={`relative py-2 text-xs font-medium text-center whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-accent)] ${
                active
                  ? 'text-[var(--color-ink)]'
                  : 'text-[var(--color-ink-muted)] hover:text-[var(--color-ink)]'
              }`}
            >
              {item.label}
              {active && (
                <span
                  aria-hidden="true"
                  className="absolute inset-x-2 bottom-0 h-[2px] bg-[var(--color-accent)]"
                />
              )}
            </button>
          );
        })}
      </nav>
    </header>
  );
}
