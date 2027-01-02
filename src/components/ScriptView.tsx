import { useState } from 'react';
import { Copy, Check, Download, Wand2, Volume2, Sparkles, Shuffle } from 'lucide-react';
import type { MakeoverScene, RoomProject } from '../types/studio';
import {
  buildFullScriptText,
  computeSceneTimeline,
  formatTimecode,
  getProjectLockedVoice,
} from '../utils/studioMath';
import { triggerBlobDownload } from '../utils/videoExporter';
import {
  ROOM_LIBRARY,
  pickNextRoomAndPalette,
  type RoomColorPalette,
  type RoomLibraryItem,
} from '../data/roomLibrary';
import {
  TOTAL_UNIQUE_RECIPES,
  buildEasyHtmlGuide,
  buildFallbackRecipeScript,
  buildStagePrompts,
  drawUniqueRecipe,
  getUsedRecipeCount,
  type DrawnRecipe,
  type RecipeScript,
  type RecipeStagePrompt,
} from '../data/designEngine';

interface ScriptViewProps {
  project: RoomProject;
  onUpdateSceneById: (sceneId: string, patch: Partial<MakeoverScene>) => void;
}

interface MakeoverPlanStep {
  card_title: string;
  action_type: 'Remove & Refresh Walls' | 'Swap & Rearrange Furniture' | 'Add Decor & Lighting';
  image_edit_prompt: string;
  voiceover_script: string;
}

interface MakeoverPlan {
  room_type: string;
  video_hook_badge: string;
  base_image_prompt: string;
  hook_voiceover: string;
  steps: MakeoverPlanStep[];
  outro_voiceover: string;
}

export function ScriptView({ project, onUpdateSceneById }: ScriptViewProps) {
  const { segments, totalSec } = computeSceneTimeline(project.scenes);
  const [copied, setCopied] = useState(false);
  const [busySceneId, setBusySceneId] = useState<string | null>(null);
  const [ttsBusyId, setTtsBusyId] = useState<string | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [selectedLibraryId, setSelectedLibraryId] = useState<string>('auto');
  const [activeSelection, setActiveSelection] = useState<{
    room: RoomLibraryItem;
    palette: RoomColorPalette;
  } | null>(null);
  const [planBusy, setPlanBusy] = useState(false);
  const [planError, setPlanError] = useState<string | null>(null);
  const [planCopied, setPlanCopied] = useState(false);
  const [makeoverPlan, setMakeoverPlan] = useState<MakeoverPlan | null>(null);
  const [activeRecipe, setActiveRecipe] = useState<{
    recipe: DrawnRecipe;
    stages: RecipeStagePrompt[];
    script: RecipeScript;
  } | null>(null);
  const [usedRecipeCount, setUsedRecipeCount] = useState<number>(() => getUsedRecipeCount());
  const [recipeCopied, setRecipeCopied] = useState(false);

  function handleSpinUniqueRecipe() {
    setPlanError(null);
    const recipe = drawUniqueRecipe(selectedLibraryId === 'auto' ? null : selectedLibraryId);
    const stages = buildStagePrompts(recipe);
    const script = buildFallbackRecipeScript(recipe);
    setActiveRecipe({ recipe, stages, script });
    setUsedRecipeCount(getUsedRecipeCount());
  }

  function buildRecipeExportPayload() {
    if (!activeRecipe) return null;
    const { recipe, stages, script } = activeRecipe;
    return {
      recipe_code: recipe.recipeCode,
      image_id: recipe.imageId,
      room_type: recipe.room.roomType,
      seed: recipe.seed,
      denoising_strength: recipe.denoisingStrength,
      pools: {
        A_palette_walls: recipe.poolA,
        B_furniture: recipe.poolB,
        C_rug: recipe.poolC,
        D_wall_styling: recipe.poolD,
        E_lighting_decor: recipe.poolE,
      },
      stages,
      narration: script,
    };
  }

  async function handleCopyRecipeJson() {
    const payload = buildRecipeExportPayload();
    if (!payload) return;
    try {
      await navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
      setRecipeCopied(true);
      setTimeout(() => setRecipeCopied(false), 1800);
    } catch {
      setPlanError('Could not copy recipe JSON automatically. Use Download .json instead.');
    }
  }

  function handleDownloadRecipeJson() {
    const payload = buildRecipeExportPayload();
    if (!payload) return;
    triggerBlobDownload(
      new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json;charset=utf-8' }),
      `${payload.recipe_code.toLowerCase()}.json`,
    );
  }

  function handleDownloadEasyGuide() {
    if (!activeRecipe) return;
    const htmlDoc = buildEasyHtmlGuide(
      activeRecipe.recipe,
      activeRecipe.stages,
      activeRecipe.script,
    );
    triggerBlobDownload(
      new Blob([htmlDoc], { type: 'text/html;charset=utf-8' }),
      `${activeRecipe.recipe.recipeCode.toLowerCase()}-OPEN_ME.html`,
    );
  }

  async function handleGenerateMakeoverPlan() {
    setPlanError(null);
    setPlanBusy(true);
    const chosen = pickNextRoomAndPalette(
      selectedLibraryId === 'auto' ? null : selectedLibraryId,
    );
    setActiveSelection(chosen);
    try {
      const res = await fetch('/api/ai/makeover-plan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          roomType: chosen.room.roomType,
          roomDescription: chosen.room.description,
          issuesToFix: chosen.room.issuesToFix,
          paletteName: chosen.palette.name,
          paletteColors: chosen.palette.colors,
          paletteLighting: chosen.palette.lighting,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setPlanError(data.error || 'Could not generate 3-step makeover plan.');
        return;
      }
      setMakeoverPlan(data as MakeoverPlan);
    } catch {
      setPlanError('Unable to reach the makeover director service.');
    } finally {
      setPlanBusy(false);
    }
  }

  async function handleCopyPlanJson() {
    if (!makeoverPlan) return;
    try {
      await navigator.clipboard.writeText(JSON.stringify(makeoverPlan, null, 2));
      setPlanCopied(true);
      setTimeout(() => setPlanCopied(false), 1800);
    } catch {
      setPlanError('Could not copy JSON automatically. Use Download .json instead.');
    }
  }

  function handleDownloadPlanJson() {
    if (!makeoverPlan) return;
    const slug = makeoverPlan.room_type.toLowerCase().replace(/[^a-z0-9]+/g, '-');
    triggerBlobDownload(
      new Blob([JSON.stringify(makeoverPlan, null, 2)], { type: 'application/json;charset=utf-8' }),
      `${slug}-makeover-plan.json`,
    );
  }

  async function handleCopy() {
    const text = buildFullScriptText(project);
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setStatusError('Could not copy to clipboard automatically. Use Download Script instead.');
    }
  }

  function handleDownload() {
    const text = buildFullScriptText(project);
    const slug = project.title.toLowerCase().replace(/[^a-z0-9]+/g, '-');
    triggerBlobDownload(new Blob([text], { type: 'text/plain;charset=utf-8' }), `${slug}-script.txt`);
  }

  async function handleDraftStage(sceneIndex: number) {
    const scene = project.scenes[sceneIndex];
    const nextScene = project.scenes[sceneIndex + 1];
    setStatusError(null);
    setBusySceneId(scene.id);
    try {
      const res = await fetch('/api/ai/script', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          roomTitle: project.title,
          sceneTitle: scene.title,
          sceneSummary: scene.summary,
          nextSceneTitle: nextScene?.title ?? '',
          pointers: scene.pointers.map((p) => ({
            id: p.id,
            label: p.label,
            itemName: p.item.itemName,
            materialNote: p.item.materialNote,
            x: p.x,
            y: p.y,
          })),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setStatusError(data.error || 'Could not draft stage script.');
        return;
      }

      const pointerUpdates = Array.isArray(data.pointerScripts) ? data.pointerScripts : [];
      onUpdateSceneById(scene.id, {
        introLine: data.introLine || scene.introLine,
        applyTransitionNote: data.applyTransitionNote || scene.applyTransitionNote,
        pointers: scene.pointers.map((p) => {
          const match = pointerUpdates.find((ps: { id?: string }) => ps.id === p.id);
          return match
            ? {
                ...p,
                voiceoverLine: match.voiceoverLine || p.voiceoverLine,
                item: { ...p.item, blendReason: match.blendReason || p.item.blendReason },
              }
            : p;
        }),
      });
    } catch {
      setStatusError('Unable to reach the script drafting service.');
    } finally {
      setBusySceneId(null);
    }
  }

  async function handleGenerateStageAudio(sceneIndex: number) {
    const scene = project.scenes[sceneIndex];
    const hasNext = sceneIndex < project.scenes.length - 1;
    const text = [
      scene.introLine,
      ...scene.pointers.map((p) => p.voiceoverLine),
      hasNext ? scene.applyTransitionNote : '',
    ]
      .filter(Boolean)
      .join(' ');
    if (!text.trim()) {
      setStatusError('Add voiceover lines before generating audio.');
      return;
    }

    setStatusError(null);
    setTtsBusyId(scene.id);
    try {
      const res = await fetch('/api/ai/tts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, voice: getProjectLockedVoice(project) }),
      });
      const data = await res.json();
      if (!res.ok) {
        setStatusError(data.error || 'Could not generate voiceover audio.');
        return;
      }
      onUpdateSceneById(scene.id, { audioDataUrl: data.dataUrl, audioVoice: data.voice });
    } catch {
      setStatusError('Unable to reach the voice generation service.');
    } finally {
      setTtsBusyId(null);
    }
  }

  return (
    <main className="flex-1 overflow-y-auto px-4 sm:px-6 md:px-10 py-6 sm:py-8">
      <div className="max-w-4xl mx-auto space-y-6 sm:space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-5 sm:pb-6 border-b border-[var(--color-hairline)]">
          <div className="min-w-0">
            <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-[var(--color-ink)]">
              Voiceover Script
            </h1>
            <p className="flex flex-wrap items-center gap-x-2.5 sm:gap-x-2 gap-y-0.5 text-xs sm:text-sm text-[var(--color-ink-muted)] mt-1.5 tabular-nums">
              <span className="break-words">{project.title}</span>
              <span className="hidden sm:inline" aria-hidden="true">·</span>
              <span className="whitespace-nowrap">{project.scenes.length} stages</span>
              <span className="hidden sm:inline" aria-hidden="true">·</span>
              <span className="font-mono whitespace-nowrap">{formatTimecode(totalSec)} runtime</span>
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 sm:gap-2.5 shrink-0">
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md border border-[var(--color-hairline-strong)] bg-[var(--color-surface)] text-xs font-medium text-[var(--color-ink)] hover:border-white/30 transition-colors whitespace-nowrap shrink-0"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-[var(--color-accent)]" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? 'Copied' : 'Copy Script'}
            </button>
            <button
              type="button"
              onClick={handleDownload}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-[var(--color-accent)] text-[var(--color-accent-ink)] hover:bg-[var(--color-accent-hover)] text-xs font-semibold transition-colors whitespace-nowrap shrink-0"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              Download .txt
            </button>
          </div>
        </div>

        {statusError && (
          <div
            role="alert"
            className="p-3.5 rounded-md bg-red-950/50 border border-red-400/40 text-xs text-red-100"
          >
            {statusError}
          </div>
        )}

        <section
          aria-labelledby="makeover-director-heading"
          className="rounded-lg border border-[var(--color-hairline-strong)] bg-[var(--color-surface)] p-4 sm:p-5 space-y-4"
        >
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="min-w-0">
              <h2
                id="makeover-director-heading"
                className="font-display text-lg font-semibold text-[var(--color-ink)]"
              >
                Makeover Design Engine
              </h2>
              <p className="flex flex-wrap items-center gap-x-2 sm:gap-x-1.5 gap-y-0.5 text-xs text-[var(--color-ink-muted)] mt-1">
                <span>
                  {TOTAL_UNIQUE_RECIPES.toLocaleString()} unique room recipes across 10 real photos and 5 design pools.
                </span>
                <span className="hidden sm:inline" aria-hidden="true">·</span>
                <span className="font-mono text-[var(--color-accent)] tabular-nums whitespace-nowrap">
                  {usedRecipeCount.toLocaleString()} / {TOTAL_UNIQUE_RECIPES.toLocaleString()} used
                </span>
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => setSelectedLibraryId('auto')}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-md border text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                  selectedLibraryId === 'auto'
                    ? 'border-[var(--color-accent)] text-[var(--color-accent)] bg-[var(--color-accent)]/10'
                    : 'border-[var(--color-hairline-strong)] text-[var(--color-ink-muted)] hover:text-[var(--color-ink)]'
                }`}
              >
                <Shuffle className="w-3.5 h-3.5" aria-hidden="true" />
                Auto-Rotate Unused
              </button>
              <button
                type="button"
                onClick={handleSpinUniqueRecipe}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md border border-[var(--color-accent)] text-[var(--color-accent)] hover:bg-[var(--color-accent)]/10 text-xs font-semibold transition-colors whitespace-nowrap shrink-0"
              >
                <Shuffle className="w-3.5 h-3.5" aria-hidden="true" />
                Spin Unique Recipe
              </button>
              <button
                type="button"
                onClick={handleGenerateMakeoverPlan}
                disabled={planBusy}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-[var(--color-accent)] text-[var(--color-accent-ink)] hover:bg-[var(--color-accent-hover)] disabled:opacity-60 text-xs font-semibold transition-colors whitespace-nowrap shrink-0"
              >
                <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                {planBusy ? 'Planning…' : 'Generate 3-Step Plan'}
              </button>
            </div>
          </div>

          <div
            aria-label="Real room photo library"
            className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 pt-1"
          >
            {ROOM_LIBRARY.map((room) => {
              const isSelected = selectedLibraryId === room.id;
              return (
                <button
                  key={room.id}
                  type="button"
                  onClick={() => setSelectedLibraryId(room.id)}
                  className={`group relative overflow-hidden rounded-md border text-left transition-colors ${
                    isSelected
                      ? 'border-[var(--color-accent)] ring-1 ring-[var(--color-accent)]'
                      : 'border-[var(--color-hairline-strong)] hover:border-white/30'
                  }`}
                >
                  <div className="aspect-[4/3] w-full overflow-hidden bg-black/30">
                    <img
                      src={room.imageUrl}
                      alt={room.roomType}
                      className="h-full w-full object-cover transition-transform duration-200 group-hover:scale-105"
                    />
                  </div>
                  <p className="px-2 py-1.5 text-[11px] font-medium text-[var(--color-ink)] truncate">
                    {room.label}
                  </p>
                </button>
              );
            })}
          </div>

          {activeSelection && (
            <div className="flex items-center gap-3 rounded-md border border-[var(--color-hairline)] p-2.5">
              <img
                src={activeSelection.room.imageUrl}
                alt={activeSelection.room.roomType}
                className="h-12 w-16 rounded object-cover shrink-0 border border-[var(--color-hairline-strong)]"
              />
              <div className="min-w-0">
                <p className="text-xs font-semibold text-[var(--color-ink)] truncate">
                  {activeSelection.room.roomType}
                </p>
                <p className="text-[11px] text-[var(--color-accent)] truncate">
                  Palette: {activeSelection.palette.name}
                </p>
              </div>
            </div>
          )}

          {planError && (
            <div
              role="alert"
              className="p-3 rounded-md bg-red-950/50 border border-red-400/40 text-xs text-red-100"
            >
              {planError}
            </div>
          )}

          {activeRecipe && (
            <div className="space-y-4 pt-4 border-t border-[var(--color-hairline)]">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                <div className="flex items-start gap-3 min-w-0">
                  <img
                    src={activeRecipe.recipe.room.imageUrl}
                    alt={activeRecipe.recipe.room.roomType}
                    className="h-14 w-20 rounded object-cover shrink-0 border border-[var(--color-hairline-strong)]"
                  />
                  <div className="space-y-1 min-w-0">
                    <p className="font-mono text-xs font-semibold tracking-wider text-[var(--color-accent)]">
                      {activeRecipe.recipe.recipeCode}
                    </p>
                    <h3 className="font-display text-base font-semibold text-[var(--color-ink)]">
                      {activeRecipe.recipe.room.roomType}
                    </h3>
                    <p className="font-mono text-[11px] text-[var(--color-ink-muted)] tabular-nums break-words">
                      Seed: {activeRecipe.recipe.seed} · Denoising: {activeRecipe.recipe.denoisingStrength} · End trim: ≤ 0.45s
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={handleDownloadEasyGuide}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-[var(--color-accent)] text-[var(--color-accent-ink)] hover:bg-[var(--color-accent-hover)] text-xs font-semibold transition-colors whitespace-nowrap shrink-0"
                  >
                    <Download className="w-3.5 h-3.5" aria-hidden="true" />
                    Download Easy Guide (.html)
                  </button>
                  <button
                    type="button"
                    onClick={handleCopyRecipeJson}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                  >
                    {recipeCopied ? (
                      <Check className="w-3.5 h-3.5 text-[var(--color-accent)]" />
                    ) : (
                      <Copy className="w-3.5 h-3.5" />
                    )}
                    {recipeCopied ? 'Copied' : 'Copy Recipe JSON'}
                  </button>
                  <button
                    type="button"
                    onClick={handleDownloadRecipeJson}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                  >
                    <Download className="w-3.5 h-3.5" aria-hidden="true" />
                    Download .json
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-5 gap-2.5">
                {[
                  { label: 'Pool A · Palette', opt: activeRecipe.recipe.poolA },
                  { label: 'Pool B · Furniture', opt: activeRecipe.recipe.poolB },
                  { label: 'Pool C · Rug', opt: activeRecipe.recipe.poolC },
                  { label: 'Pool D · Walls', opt: activeRecipe.recipe.poolD },
                  { label: 'Pool E · Lights', opt: activeRecipe.recipe.poolE },
                ].map(({ label, opt }) => (
                  <div
                    key={opt.code}
                    className="rounded-md border border-[var(--color-hairline)] p-2.5 space-y-1"
                  >
                    <p className="font-mono text-[10px] uppercase tracking-wide text-[var(--color-accent)]">
                      {label} ({opt.code})
                    </p>
                    <p className="text-xs font-medium text-[var(--color-ink)] leading-snug">
                      {opt.name}
                    </p>
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {activeRecipe.stages.map((st) => (
                  <article
                    key={st.key}
                    className="rounded-md border border-[var(--color-hairline)] p-3.5 space-y-2"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-mono text-[11px] text-[var(--color-accent)]">
                          Stage {st.stage}/7 · {st.actionType}
                        </p>
                        <h4 className="font-display text-sm font-semibold text-[var(--color-ink)] mt-0.5">
                          {st.title}
                        </h4>
                      </div>
                      <span className="font-mono text-[11px] text-[var(--color-ink-subtle)] shrink-0 tabular-nums">
                        d={st.denoisingStrength}
                      </span>
                    </div>
                    <p className="text-xs text-[var(--color-ink)] leading-relaxed">
                      <span className="font-semibold text-[var(--color-accent)]">Voiceover: </span>
                      {activeRecipe.script[st.key]}
                    </p>
                    <p className="text-[11px] text-[var(--color-ink-muted)] leading-relaxed">
                      <span className="font-mono text-[var(--color-ink)]">Positive: </span>
                      {st.positive}
                    </p>
                    <p className="text-[11px] text-[var(--color-ink-subtle)] leading-relaxed">
                      <span className="font-mono text-[var(--color-ink-muted)]">Negative: </span>
                      {st.negative}
                    </p>
                  </article>
                ))}
              </div>
            </div>
          )}

          {makeoverPlan && (
            <div className="space-y-4 pt-3 border-t border-[var(--color-hairline)]">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                <div className="space-y-1 min-w-0">
                  <p className="font-mono text-[11px] uppercase tracking-wider text-[var(--color-accent)]">
                    {makeoverPlan.video_hook_badge}
                  </p>
                  <h3 className="font-display text-base font-semibold text-[var(--color-ink)]">
                    {makeoverPlan.room_type}
                  </h3>
                  <p className="text-xs text-[var(--color-ink-muted)] break-words">
                    <span className="font-medium text-[var(--color-ink)]">Hook: </span>
                    {makeoverPlan.hook_voiceover}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={handleCopyPlanJson}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                  >
                    {planCopied ? (
                      <Check className="w-3.5 h-3.5 text-[var(--color-accent)]" />
                    ) : (
                      <Copy className="w-3.5 h-3.5" />
                    )}
                    {planCopied ? 'Copied' : 'Copy JSON'}
                  </button>
                  <button
                    type="button"
                    onClick={handleDownloadPlanJson}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                  >
                    <Download className="w-3.5 h-3.5" aria-hidden="true" />
                    Download .json
                  </button>
                </div>
              </div>

              <div className="rounded-md border border-[var(--color-hairline)] p-3 space-y-1">
                <p className="font-mono text-[11px] text-[var(--color-ink-subtle)]">
                  base_image_prompt
                </p>
                <p className="text-xs text-[var(--color-ink)] leading-relaxed">
                  {makeoverPlan.base_image_prompt}
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {makeoverPlan.steps.map((step, i) => (
                  <article
                    key={`${step.action_type}-${i}`}
                    className="rounded-md border border-[var(--color-hairline)] p-3.5 space-y-2"
                  >
                    <div>
                      <p className="font-mono text-[11px] text-[var(--color-accent)]">
                        Step {i + 1} · {step.action_type}
                      </p>
                      <h4 className="font-display text-sm font-semibold text-[var(--color-ink)] mt-0.5">
                        {step.card_title}
                      </h4>
                    </div>
                    <p className="text-xs text-[var(--color-ink-muted)] leading-relaxed">
                      <span className="font-medium text-[var(--color-ink)]">Voiceover: </span>
                      {step.voiceover_script}
                    </p>
                    <p className="text-[11px] text-[var(--color-ink-subtle)] leading-relaxed">
                      {step.image_edit_prompt}
                    </p>
                  </article>
                ))}
              </div>

              <p className="text-xs text-[var(--color-ink-muted)]">
                <span className="font-medium text-[var(--color-ink)]">Outro CTA: </span>
                {makeoverPlan.outro_voiceover}
              </p>
            </div>
          )}
        </section>

        <div className="divide-y divide-[var(--color-hairline)]">
          {project.scenes.map((scene, index) => {
            const seg = segments[index];
            return (
              <section key={scene.id} className="py-7 space-y-5">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <p className="font-mono text-xs text-[var(--color-accent)] tabular-nums">
                      {formatTimecode(seg.startSec)} – {formatTimecode(seg.endSec)}
                    </p>
                    <h2 className="font-display text-xl font-semibold text-[var(--color-ink)] mt-0.5">
                      0{index + 1}. {scene.title}
                    </h2>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => handleDraftStage(index)}
                      disabled={busySceneId === scene.id}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-[var(--color-hairline-strong)] bg-[var(--color-surface)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] disabled:opacity-60 transition-colors whitespace-nowrap shrink-0"
                    >
                      <Wand2 className="w-3.5 h-3.5" aria-hidden="true" />
                      {busySceneId === scene.id ? 'Drafting…' : 'Draft Lines'}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleGenerateStageAudio(index)}
                      disabled={ttsBusyId === scene.id}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-[var(--color-hairline-strong)] bg-[var(--color-surface)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] disabled:opacity-60 transition-colors whitespace-nowrap shrink-0"
                    >
                      <Volume2 className="w-3.5 h-3.5" aria-hidden="true" />
                      {ttsBusyId === scene.id ? 'Rendering…' : 'Generate Voice'}
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-[180px_1fr] gap-5 items-start">
                  <div className="space-y-2">
                    <img
                      src={scene.imageUrl}
                      alt={scene.imageAlt || scene.title}
                      referrerPolicy="no-referrer"
                      className="w-full aspect-video object-cover rounded-md border border-[var(--color-hairline-strong)]"
                    />
                    {scene.audioDataUrl && (
                      <audio controls src={scene.audioDataUrl} className="w-full h-8" />
                    )}
                  </div>

                  <div className="space-y-4">
                    <div>
                      <p className="text-[11px] font-medium text-[var(--color-ink-subtle)] mb-1">
                        Opening line
                      </p>
                      <p className="text-sm text-[var(--color-ink)] leading-relaxed">
                        {scene.introLine}
                      </p>
                    </div>

                    {scene.pointers.map((pointer, pi) => (
                      <div key={pointer.id} className="pl-4 border-l border-[var(--color-hairline-strong)] space-y-1">
                        <p className="text-xs font-medium text-[var(--color-accent)]">
                          <span>Pointer {pi + 1}: {pointer.label}</span>
                          <span className="mx-1.5 text-[var(--color-ink-subtle)]" aria-hidden="true">·</span>
                          <span className="text-[var(--color-ink-muted)]">
                            Shows {pointer.item.itemName} on screen first
                          </span>
                        </p>
                        <p className="text-sm text-[var(--color-ink)] leading-relaxed">
                          {pointer.voiceoverLine}
                        </p>
                      </div>
                    ))}

                    {index < project.scenes.length - 1 && scene.applyTransitionNote && (
                      <p className="text-xs text-[var(--color-ink-muted)] pt-1">
                        <span className="font-semibold text-[var(--color-ink)]">Apply to room transition: </span>
                        {scene.applyTransitionNote}
                      </p>
                    )}
                  </div>
                </div>
              </section>
            );
          })}
        </div>
      </div>
    </main>
  );
}
