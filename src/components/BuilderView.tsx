import { useEffect, useRef, useState } from 'react';
import JSZip from 'jszip';
import {
  ArrowRight,
  Check,
  ClipboardPaste,
  Copy,
  Download,
  FolderArchive,
  ImagePlus,
  Loader2,
  Play,
  RotateCcw,
  Shuffle,
  Sparkles,
  Square,
  Trash2,
  Upload,
} from 'lucide-react';
import {
  FINAL_RECIPE_STAGE_INDEX,
  RECIPE_STAGE_COUNT,
  buildEasyHtmlGuide,
  type DrawnRecipe,
  type RecipeScript,
  type RecipeStagePrompt,
} from '../data/designEngine';
import { ROOM_LIBRARY } from '../data/roomLibrary';
import type { RoomProject } from '../types/studio';
import {
  DEFAULT_POLLINATIONS_MODEL,
  POLLINATIONS_EDIT_MODELS,
  buildPipelineGeminiBrief,
  buildPreservationEditPrompt,
  buildProjectFromBuilder,
  buildRecipeJsonPayload,
  countPastedStages,
  dataUrlToUint8Array,
  formatStagePromptForCopy,
  getEffectiveStagePrompt,
  getImageExtFromDataUrl,
  getStageDownloadFilename,
  readFileAsDataUrl,
  resolveFallbackImageForStage,
} from '../utils/builderHelpers';
import { triggerBlobDownload } from '../utils/videoExporter';

interface BuilderViewProps {
  recipe: DrawnRecipe;
  stages: RecipeStagePrompt[];
  script: RecipeScript;
  pastedImages: Record<number, string>;
  customBaseImage?: string;
  promptOverrides?: Record<number, string>;
  onSelectRoom: (roomId: string | null) => void;
  onSpinRecipe: (preferredRoomId?: string | null) => void;
  onSetStageImage: (stageNum: number, dataUrl: string) => void;
  onClearStageImage: (stageNum: number) => void;
  onSetCustomBaseImage: (dataUrl: string | undefined) => void;
  onSetPromptOverride: (stageNum: number, promptText: string) => void;
  onClearPromptOverride: (stageNum: number) => void;
  onBuildProject: (project: RoomProject, openPreview: boolean) => void;
}

export function BuilderView({
  recipe,
  stages,
  script,
  pastedImages,
  customBaseImage,
  promptOverrides = {},
  onSelectRoom,
  onSpinRecipe,
  onSetStageImage,
  onClearStageImage,
  onSetCustomBaseImage,
  onSetPromptOverride,
  onClearPromptOverride,
  onBuildProject,
}: BuilderViewProps) {
  const [copiedStage, setCopiedStage] = useState<number | null>(null);
  const [copiedRefStage, setCopiedRefStage] = useState<number | null>(null);
  const [focusedStage, setFocusedStage] = useState<number | null>(null);
  const [dragOverStage, setDragOverStage] = useState<number | null>(null);
  const [zipBusy, setZipBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedModel, setSelectedModel] = useState<string>(DEFAULT_POLLINATIONS_MODEL);
  const [generatingStage, setGeneratingStage] = useState<number | null>(null);
  const [chainRunning, setChainRunning] = useState(false);
  const [hasPollinationsKey, setHasPollinationsKey] = useState<boolean | null>(null);
  const fileInputRefs = useRef<Record<number, HTMLInputElement | null>>({});
  const customBaseInputRef = useRef<HTMLInputElement | null>(null);
  const chainStopRef = useRef(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    let active = true;
    fetch('/api/health')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!active || !data || typeof data !== 'object') return;
        if (typeof (data as { hasPollinationsKey?: unknown }).hasPollinationsKey === 'boolean') {
          setHasPollinationsKey((data as { hasPollinationsKey: boolean }).hasPollinationsKey);
        }
      })
      .catch(() => {
        // Ignore health-check errors silently; generate calls surface explicit errors
      });
    return () => {
      active = false;
      abortControllerRef.current?.abort();
    };
  }, []);

  const hasCustomBase =
    typeof customBaseImage === 'string' && customBaseImage.trim().length > 0;
  const effectiveBaseUrl = hasCustomBase ? customBaseImage : recipe.room.imageUrl;
  const pastedCount = countPastedStages(pastedImages, stages.length);
  const progressPct = Math.round((pastedCount / Math.max(1, stages.length)) * 100);
  const baseFilename = hasCustomBase
    ? `my_room.${getImageExtFromDataUrl(customBaseImage)}`
    : recipe.room.imageUrl.split('/').pop() || 'base_room.jpg';
  const isBusyGenerating = generatingStage !== null || chainRunning;

  function showNotice(msg: string) {
    setError(null);
    setNotice(msg);
    setTimeout(() => {
      setNotice((curr) => (curr === msg ? null : curr));
    }, 3200);
  }

  async function ingestCustomBaseFile(file: File | Blob) {
    if (!file.type.startsWith('image/')) {
      setError('Please upload an image file (PNG, JPG, or WebP) for your room.');
      return;
    }
    try {
      const dataUrl = await readFileAsDataUrl(file);
      onSetCustomBaseImage(dataUrl);
      showNotice('Your room photo is now set as the Stage 0 reference.');
    } catch {
      setError('Could not read that room photo. Try another PNG, JPG, or WebP file.');
    }
  }

  async function requestPollinationsEdit(
    stage: RecipeStagePrompt,
    referenceImageUrl: string,
    signal?: AbortSignal
  ): Promise<string> {
    const rawPrompt = getEffectiveStagePrompt(stage, promptOverrides);
    const prompt = buildPreservationEditPrompt(rawPrompt);
    const seed = recipe.seed + stage.stage;

    const response = await fetch('/api/ai/pollinations-edit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal,
      body: JSON.stringify({
        imageDataUrl: referenceImageUrl,
        prompt,
        model: selectedModel,
        seed,
      }),
    });

    let payload: { dataUrl?: string; error?: string } | null = null;
    try {
      payload = (await response.json()) as { dataUrl?: string; error?: string };
    } catch {
      payload = null;
    }

    if (!response.ok || !payload?.dataUrl) {
      throw new Error(
        payload?.error || `Generation failed (HTTP ${response.status}). Please try again.`
      );
    }

    return payload.dataUrl;
  }

  async function handleGenerateStage(stage: RecipeStagePrompt, refUrl: string) {
    if (isBusyGenerating) return;
    setError(null);
    setGeneratingStage(stage.stage);
    const controller = new AbortController();
    abortControllerRef.current = controller;
    try {
      const dataUrl = await requestPollinationsEdit(stage, refUrl, controller.signal);
      onSetStageImage(stage.stage, dataUrl);
      showNotice(`Stage ${stage.stage} generated and ready as the next reference.`);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        showNotice('Generation cancelled.');
      } else {
        setError(
          err instanceof Error
            ? err.message
            : 'Could not generate that image right now.'
        );
      }
    } finally {
      abortControllerRef.current = null;
      setGeneratingStage(null);
    }
  }

  function handleStopChain() {
    chainStopRef.current = true;
    abortControllerRef.current?.abort();
  }

  async function handleGenerateAllStages() {
    if (isBusyGenerating) return;
    setError(null);
    setChainRunning(true);
    chainStopRef.current = false;

    let latestRef = effectiveBaseUrl;
    let completed = 0;

    try {
      for (const st of stages) {
        if (chainStopRef.current) break;
        setGeneratingStage(st.stage);
        const controller = new AbortController();
        abortControllerRef.current = controller;
        const dataUrl = await requestPollinationsEdit(st, latestRef, controller.signal);
        onSetStageImage(st.stage, dataUrl);
        latestRef = dataUrl;
        completed += 1;
      }
      if (chainStopRef.current) {
        showNotice(`Stopped after generating ${completed} of ${stages.length} stages.`);
      } else {
        showNotice(`All ${stages.length} stages generated sequentially from your starting room.`);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        showNotice(`Stopped after generating ${completed} of ${stages.length} stages.`);
      } else {
        const msg =
          err instanceof Error ? err.message : 'Chained generation stopped unexpectedly.';
        setError(completed > 0 ? `${msg} (Saved ${completed} generated stages.)` : msg);
      }
    } finally {
      abortControllerRef.current = null;
      chainStopRef.current = false;
      setGeneratingStage(null);
      setChainRunning(false);
    }
  }

  async function ingestFileForStage(stageNum: number, file: File | Blob) {
    if (!file.type.startsWith('image/')) {
      setError('Please paste or upload an image file (PNG, JPG, or WebP).');
      return;
    }
    try {
      const dataUrl = await readFileAsDataUrl(file);
      onSetStageImage(stageNum, dataUrl);
      showNotice(`Stage ${stageNum} image added.`);
    } catch {
      setError('Could not read that image. Try saving it and uploading it again.');
    }
  }

  async function handleCopyPrompt(stage: RecipeStagePrompt) {
    const text = getEffectiveStagePrompt(stage, promptOverrides);
    try {
      await navigator.clipboard.writeText(text);
      setCopiedStage(stage.stage);
      setTimeout(() => setCopiedStage((c) => (c === stage.stage ? null : c)), 1800);
    } catch {
      setError('Clipboard copy was blocked. Select the prompt text and press Ctrl+C.');
    }
  }

  async function handleClipboardButtonPaste(stageNum: number) {
    setError(null);
    if (!navigator.clipboard || typeof navigator.clipboard.read !== 'function') {
      setError('Click the box and press Ctrl+V (or Cmd+V on Mac) to paste your image.');
      return;
    }
    try {
      const items = await navigator.clipboard.read();
      for (const item of items) {
        const imgType = item.types.find((t) => t.startsWith('image/'));
        if (imgType) {
          const blob = await item.getType(imgType);
          await ingestFileForStage(stageNum, blob);
          return;
        }
      }
      setError('No image found on your clipboard yet. Right-click the Gemini image and choose Copy Image first.');
    } catch {
      setError('Browser blocked clipboard access — click inside the box and press Ctrl+V (or Cmd+V) instead.');
    }
  }

  async function handleZonePaste(
    stageNum: number,
    event: React.ClipboardEvent<HTMLDivElement>
  ) {
    const items = event.clipboardData?.items;
    if (!items) return;
    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      if (item.type.startsWith('image/')) {
        event.preventDefault();
        const file = item.getAsFile();
        if (file) {
          await ingestFileForStage(stageNum, file);
        }
        return;
      }
    }
    setError('Clipboard did not contain an image. Copy the image directly or use Upload.');
  }

  async function handleZoneDrop(
    stageNum: number,
    event: React.DragEvent<HTMLDivElement>
  ) {
    event.preventDefault();
    setDragOverStage(null);
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      await ingestFileForStage(stageNum, file);
    }
  }

  function handleDownloadStageImage(stageNum: number, dataUrl: string) {
    const bytes = dataUrlToUint8Array(dataUrl);
    if (!bytes) return;
    const filename = getStageDownloadFilename(stageNum, dataUrl);
    const mimeMatch = /^data:([^;]+);/.exec(dataUrl);
    const mime = mimeMatch ? mimeMatch[1] : 'image/png';
    const copy = new Uint8Array(bytes.byteLength);
    copy.set(bytes);
    triggerBlobDownload(new Blob([copy], { type: mime }), filename);
  }

  async function handleCopyReferenceImage(stageNum: number, imageUrl: string) {
    setError(null);
    if (
      typeof ClipboardItem === 'undefined' ||
      !navigator.clipboard ||
      typeof navigator.clipboard.write !== 'function'
    ) {
      setError('Image clipboard copy is not supported here — use Save Ref to download the image.');
      return;
    }
    try {
      const img = await new Promise<HTMLImageElement>((resolve, reject) => {
        const el = new Image();
        el.crossOrigin = 'anonymous';
        el.onload = () => resolve(el);
        el.onerror = () => reject(new Error('Failed to load reference image.'));
        el.src = imageUrl;
      });
      const canvas = document.createElement('canvas');
      canvas.width = img.naturalWidth || img.width;
      canvas.height = img.naturalHeight || img.height;
      const ctx = canvas.getContext('2d');
      if (!ctx) throw new Error('Canvas unavailable.');
      ctx.drawImage(img, 0, 0);
      const pngBlob = await new Promise<Blob>((resolve, reject) => {
        canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('Blob failed.'))), 'image/png');
      });
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': pngBlob })]);
      setCopiedRefStage(stageNum);
      setTimeout(() => setCopiedRefStage((c) => (c === stageNum ? null : c)), 1800);
      showNotice(`Stage ${stageNum} reference image copied — paste it straight into Gemini!`);
    } catch {
      setError('Could not copy the reference image directly — click Save Ref to download it instead.');
    }
  }

  async function handleDownloadReferenceImage(
    stageNum: number,
    imageUrl: string,
    suggestedName: string
  ) {
    setError(null);
    if (imageUrl.startsWith('data:')) {
      const bytes = dataUrlToUint8Array(imageUrl);
      if (!bytes) return;
      const mimeMatch = /^data:([^;]+);/.exec(imageUrl);
      const mime = mimeMatch ? mimeMatch[1] : 'image/png';
      const copy = new Uint8Array(bytes.byteLength);
      copy.set(bytes);
      triggerBlobDownload(new Blob([copy], { type: mime }), suggestedName);
      return;
    }
    try {
      const res = await fetch(imageUrl);
      if (!res.ok) throw new Error('Download failed.');
      triggerBlobDownload(await res.blob(), suggestedName);
    } catch {
      setError(`Could not download ${suggestedName}. Right-click the reference image and save it.`);
    }
  }

  async function handleDownloadPipelineZip() {
    setError(null);
    setZipBusy(true);
    try {
      const zip = new JSZip();
      const recipePayload = buildRecipeJsonPayload(recipe, stages, script);
      zip.file('recipe.json', JSON.stringify(recipePayload, null, 2));

      const geminiBrief = buildPipelineGeminiBrief(recipe, stages, script, baseFilename);
      zip.file('00_READ_ME_FIRST_FOR_GEMINI.txt', geminiBrief);

      const easyHtml = buildEasyHtmlGuide(recipe, stages, script);
      zip.file('OPEN_ME.html', easyHtml);

      try {
        if (hasCustomBase) {
          const bytes = dataUrlToUint8Array(customBaseImage);
          if (bytes) {
            const ext = getImageExtFromDataUrl(customBaseImage);
            zip.file(`base_room.${ext}`, bytes);
          }
        } else {
          const res = await fetch(recipe.room.imageUrl);
          if (res.ok) {
            const ext = baseFilename.split('.').pop()?.toLowerCase() || 'jpg';
            zip.file(`base_room.${ext}`, await res.blob());
          }
        }
      } catch {
        // Keep generating zip even if base room fetch fails offline
      }

      for (const st of stages) {
        const dataUrl = pastedImages[st.stage];
        if (!dataUrl) continue;
        const bytes = dataUrlToUint8Array(dataUrl);
        if (bytes) {
          const filename = getStageDownloadFilename(st.stage, dataUrl);
          zip.file(filename, bytes);
        }
      }

      const blob = await zip.generateAsync({ type: 'blob' });
      triggerBlobDownload(
        blob,
        `manual_stages-${recipe.recipeCode.toLowerCase()}.zip`
      );
      showNotice(
        `Downloaded ZIP with ${pastedCount} pasted stage ${
          pastedCount === 1 ? 'image' : 'images'
        } and recipe.json.`
      );
    } catch {
      setError('Could not create the ZIP pack in this browser.');
    } finally {
      setZipBusy(false);
    }
  }

  function handleBuild(openPreview: boolean) {
    setError(null);
    const project = buildProjectFromBuilder(
      recipe,
      stages,
      script,
      pastedImages,
      undefined,
      customBaseImage
    );
    onBuildProject(project, openPreview);
  }

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[var(--color-canvas)]">
      <main className="flex-1 overflow-y-auto px-4 sm:px-8 py-6 sm:py-8 pb-8 sm:pb-12">
        <div className="max-w-5xl mx-auto space-y-6 sm:space-y-7">
          {/* Header */}
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-5 sm:pb-6 border-b border-[var(--color-hairline)]">
            <div className="space-y-1.5 min-w-0">
              <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-[var(--color-ink)]">
                Stage Builder
              </h1>
              <p className="flex flex-wrap items-center gap-x-2.5 sm:gap-x-2 gap-y-0.5 text-xs sm:text-sm text-[var(--color-ink-muted)] tabular-nums">
                <span className="font-mono text-[var(--color-accent)] whitespace-nowrap">{recipe.recipeCode}</span>
                <span className="hidden sm:inline" aria-hidden="true">·</span>
                <span className="whitespace-nowrap">{recipe.room.roomType}</span>
                <span className="hidden sm:inline" aria-hidden="true">·</span>
                <span className="whitespace-nowrap">
                  {pastedCount} of {stages.length} images ready
                </span>
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 sm:gap-2.5 shrink-0">
              <button
                type="button"
                onClick={() => onSpinRecipe(null)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-md border border-[var(--color-hairline-strong)] bg-[var(--color-surface)] text-xs font-medium text-[var(--color-ink)] hover:border-white/30 transition-colors whitespace-nowrap shrink-0"
              >
                <Shuffle className="w-3.5 h-3.5" aria-hidden="true" />
                New Recipe
              </button>
              <button
                type="button"
                onClick={() => handleBuild(false)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-md bg-[var(--color-accent)] text-[var(--color-accent-ink)] hover:bg-[var(--color-accent-hover)] text-xs font-semibold transition-colors whitespace-nowrap shrink-0"
              >
                <Play className="w-3.5 h-3.5 fill-current" aria-hidden="true" />
                Build Makeover
              </button>
            </div>
          </div>

          {/* Quiet instructions + progress */}
          <div className="space-y-3">
            <p className="text-sm text-[var(--color-ink-muted)] leading-relaxed max-w-3xl">
              Upload your own room photo or pick one below, edit any stage prompt if you like, and click <span className="font-semibold text-[var(--color-ink)]">Generate</span> (or <span className="font-semibold text-[var(--color-ink)]">Generate All {stages.length}</span>) to chain each edit directly onto the previous result. You can still copy prompts and paste images manually anytime.
            </p>
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs text-[var(--color-ink-muted)] tabular-nums">
                <span>Progress</span>
                <span className="font-mono text-[var(--color-ink)]">
                  {pastedCount} / {stages.length} stages ({progressPct}%)
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-[var(--color-surface-elevated)] overflow-hidden">
                <div
                  className="h-full bg-[var(--color-accent)] transition-all duration-200"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
            </div>
          </div>

          {/* Starting room selector strip */}
          <section aria-label="Starting room photo" className="space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5">
              <h2 className="text-xs font-semibold text-[var(--color-ink)]">
                Starting Room Photo (Stage 0 reference)
              </h2>
              <div className="flex flex-wrap items-center gap-3">
                <input
                  ref={customBaseInputRef}
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  className="sr-only"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) void ingestCustomBaseFile(file);
                    e.target.value = '';
                  }}
                />
                {hasCustomBase && (
                  <button
                    type="button"
                    onClick={() => onSetCustomBaseImage(undefined)}
                    className="text-xs text-[var(--color-ink-muted)] hover:text-[var(--color-ink)] underline whitespace-nowrap shrink-0"
                  >
                    Use library photo
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => onSelectRoom(null)}
                  className="text-xs text-[var(--color-accent)] hover:underline whitespace-nowrap shrink-0"
                >
                  Pick random unused room
                </button>
              </div>
            </div>
            <div className="grid grid-cols-5 sm:grid-cols-10 gap-2">
              {ROOM_LIBRARY.map((room) => {
                const selected = !hasCustomBase && room.id === recipe.room.id;
                return (
                  <button
                    key={room.id}
                    type="button"
                    title={room.roomType}
                    onClick={() => onSelectRoom(room.id)}
                    className={`overflow-hidden rounded-md border transition-colors ${
                      selected
                        ? 'border-[var(--color-accent)] ring-1 ring-[var(--color-accent)]'
                        : 'border-[var(--color-hairline)] hover:border-white/30 opacity-80 hover:opacity-100'
                    }`}
                  >
                    <img
                      src={room.imageUrl}
                      alt={room.roomType}
                      referrerPolicy="no-referrer"
                      className="w-full aspect-square object-cover"
                    />
                  </button>
                );
              })}
            </div>
          </section>

          {/* Pollinations Chained Edit Control Bar */}
          <section
            aria-label="Chained image edit controls"
            className="rounded-lg border border-[var(--color-hairline-strong)] bg-[var(--color-surface)] p-3.5 sm:p-4 space-y-2.5"
          >
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <div className="w-12 h-9 rounded overflow-hidden border border-[var(--color-hairline-strong)] bg-black/40 shrink-0">
                  <img
                    src={effectiveBaseUrl}
                    alt="Active Stage 0 base room"
                    referrerPolicy="no-referrer"
                    className="w-full h-full object-cover"
                  />
                </div>
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-[var(--color-ink)] truncate">
                    {hasCustomBase ? 'Custom room photo active' : `Library room: ${recipe.room.roomType}`}
                  </p>
                  <p className="text-[11px] text-[var(--color-ink-muted)] leading-snug">
                    {chainRunning && generatingStage !== null
                      ? `Generating Stage ${generatingStage}/${FINAL_RECIPE_STAGE_INDEX} from previous image…`
                      : 'Each stage edits the previous image while locking the rest of the room.'}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap sm:flex-nowrap items-center gap-2 shrink-0">
                <label htmlFor="pollinations-model-select" className="sr-only">
                  Image edit model
                </label>
                <select
                  id="pollinations-model-select"
                  value={selectedModel}
                  onChange={(e) => setSelectedModel(e.target.value)}
                  disabled={isBusyGenerating}
                  className="w-full sm:w-auto h-9 px-2.5 rounded-md border border-[var(--color-hairline-strong)] bg-[var(--color-canvas)] text-xs font-medium text-[var(--color-ink)] focus:outline-none focus:border-[var(--color-accent)] disabled:opacity-60"
                >
                  {POLLINATIONS_EDIT_MODELS.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.label} ({m.note})
                    </option>
                  ))}
                </select>

                <button
                  type="button"
                  disabled={isBusyGenerating}
                  onClick={() => customBaseInputRef.current?.click()}
                  className="flex-1 sm:flex-none h-9 inline-flex items-center justify-center gap-1.5 px-3 rounded-md border border-[var(--color-hairline-strong)] bg-[var(--color-canvas)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] disabled:opacity-60 transition-colors whitespace-nowrap shrink-0"
                >
                  <Upload className="w-3.5 h-3.5" aria-hidden="true" />
                  {hasCustomBase ? 'Replace Photo' : 'Upload Own Photo'}
                </button>

                {chainRunning ? (
                  <button
                    type="button"
                    onClick={handleStopChain}
                    className="flex-1 sm:flex-none h-9 inline-flex items-center justify-center gap-1.5 px-3.5 rounded-md border border-red-400/50 bg-red-950/50 text-xs font-semibold text-red-100 hover:bg-red-900/50 transition-colors whitespace-nowrap shrink-0"
                  >
                    <Square className="w-3 h-3 fill-current" aria-hidden="true" />
                    Stop
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled={isBusyGenerating}
                    onClick={() => void handleGenerateAllStages()}
                    className="flex-1 sm:flex-none h-9 inline-flex items-center justify-center gap-1.5 px-3.5 rounded-md bg-[var(--color-accent)] text-[var(--color-accent-ink)] hover:bg-[var(--color-accent-hover)] disabled:opacity-60 text-xs font-semibold transition-colors whitespace-nowrap shrink-0"
                  >
                    <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                    Generate All {stages.length}
                  </button>
                )}
              </div>
            </div>

            {hasPollinationsKey === false && (
              <p className="text-[11px] text-[var(--color-ink-muted)] border-t border-[var(--color-hairline)] pt-2">
                Add <span className="font-mono text-[var(--color-ink)]">POLLINATIONS_API_KEY</span> in Settings → Secrets to turn on direct generation.
              </p>
            )}
          </section>

          {error && (
            <div
              role="alert"
              className="px-4 py-3 rounded-md border border-red-400/40 bg-red-950/40 text-xs text-red-100"
            >
              {error}
            </div>
          )}

          {notice && (
            <div
              role="status"
              className="px-4 py-3 rounded-md border border-[var(--color-accent)]/40 bg-[var(--color-surface)] text-xs text-[var(--color-ink)]"
            >
              {notice}
            </div>
          )}

          {/* 8 Stage Prompt + Reference Image + Paste Boxes */}
          <div className="space-y-5">
            {stages.map((st) => {
              const pastedUrl = pastedImages[st.stage];
              const hasExactPrev =
                st.stage === 0 ? true : Boolean(pastedImages[st.stage - 1]);
              const refUrl =
                st.stage === 0
                  ? effectiveBaseUrl
                  : resolveFallbackImageForStage(
                      st.stage - 1,
                      pastedImages,
                      effectiveBaseUrl
                    );
              const refFilename =
                st.stage === 0
                  ? baseFilename
                  : hasExactPrev
                  ? getStageDownloadFilename(st.stage - 1, pastedImages[st.stage - 1])
                  : baseFilename;
              const refCaption =
                st.stage === 0
                  ? hasCustomBase
                    ? `Your uploaded photo (${baseFilename})`
                    : `Base photo (${baseFilename})`
                  : hasExactPrev
                  ? `From Stage ${st.stage - 1} (${refFilename})`
                  : `Waiting for Stage ${st.stage - 1} — showing closest photo`;
              const isDrag = dragOverStage === st.stage;
              const isFocused = focusedStage === st.stage;
              const isCopied = copiedStage === st.stage;
              const isRefCopied = copiedRefStage === st.stage;
              const isStageGenerating = generatingStage === st.stage;
              const isPromptOverridden = promptOverrides[st.stage] !== undefined;
              const promptFieldValue = isPromptOverridden
                ? promptOverrides[st.stage]
                : formatStagePromptForCopy(st);

              return (
                <article
                  key={st.key}
                  className={`rounded-lg border bg-[var(--color-surface)] p-4 sm:p-5 space-y-4 transition-colors ${
                    pastedUrl
                      ? 'border-[var(--color-accent)]/55'
                      : isStageGenerating
                      ? 'border-[var(--color-accent)]'
                      : 'border-[var(--color-hairline-strong)]'
                  }`}
                >
                  {/* Top Row: Stage Title + Copy Prompt / Generate */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3.5 border-b border-[var(--color-hairline)]">
                    <div className="min-w-0">
                      <p className="flex flex-wrap items-center gap-x-2 sm:gap-x-1.5 gap-y-0.5 text-xs text-[var(--color-ink-muted)] tabular-nums">
                        <span className="font-mono text-[var(--color-accent)] whitespace-nowrap">
                          Stage {st.stage}/{FINAL_RECIPE_STAGE_INDEX}
                        </span>
                        <span className="hidden sm:inline" aria-hidden="true">·</span>
                        <span className="whitespace-nowrap">{st.actionType}</span>
                        <span className="hidden sm:inline" aria-hidden="true">·</span>
                        <span className="font-mono text-[var(--color-ink-subtle)] whitespace-nowrap">
                          {isStageGenerating
                            ? 'Generating…'
                            : pastedUrl
                            ? 'Ready'
                            : `Save as stage_${st.stage}.png`}
                        </span>
                      </p>
                      <h3 className="font-display text-base sm:text-lg font-semibold text-[var(--color-ink)] mt-0.5 break-words">
                        {String(st.stage + 1).padStart(2, '0')}. {st.title}
                      </h3>
                    </div>

                    <div className="flex flex-wrap sm:flex-nowrap items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => handleCopyPrompt(st)}
                        className="flex-1 sm:flex-none inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-md border border-[var(--color-hairline-strong)] bg-[var(--color-canvas)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                      >
                        {isCopied ? (
                          <Check className="w-3.5 h-3.5 text-[var(--color-accent)]" aria-hidden="true" />
                        ) : (
                          <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                        )}
                        {isCopied ? 'Copied' : 'Copy Prompt'}
                      </button>
                      <button
                        type="button"
                        disabled={isBusyGenerating}
                        onClick={() => void handleGenerateStage(st, refUrl)}
                        className="flex-1 sm:flex-none inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-md bg-[var(--color-accent)] text-[var(--color-accent-ink)] hover:bg-[var(--color-accent-hover)] disabled:opacity-60 text-xs font-semibold transition-colors whitespace-nowrap shrink-0"
                      >
                        {isStageGenerating ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                        ) : (
                          <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                        )}
                        {isStageGenerating
                          ? 'Generating…'
                          : pastedUrl
                          ? 'Regenerate'
                          : 'Generate'}
                      </button>
                    </div>
                  </div>

                  {/* Editable Edit Prompt & Voiceover */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <label
                        htmlFor={`stage-prompt-${st.stage}`}
                        className="text-[11px] font-semibold text-[var(--color-ink-muted)]"
                      >
                        Edit prompt (adds onto the reference image without changing anything else)
                      </label>
                      {isPromptOverridden && (
                        <button
                          type="button"
                          onClick={() => onClearPromptOverride(st.stage)}
                          className="inline-flex items-center gap-1 text-[11px] text-[var(--color-accent)] hover:underline whitespace-nowrap shrink-0"
                        >
                          <RotateCcw className="w-3 h-3" aria-hidden="true" />
                          Reset prompt
                        </button>
                      )}
                    </div>
                    <textarea
                      id={`stage-prompt-${st.stage}`}
                      rows={4}
                      value={promptFieldValue}
                      onChange={(e) => onSetPromptOverride(st.stage, e.target.value)}
                      className="w-full font-sans text-xs leading-relaxed text-[var(--color-ink)] bg-[var(--color-canvas)] border border-[var(--color-hairline)] focus:border-[var(--color-accent)] focus:outline-none rounded-md p-3.5 resize-y"
                    />
                    <p className="text-xs text-[var(--color-ink-muted)] leading-relaxed">
                      <span className="font-semibold text-[var(--color-ink)]">Voiceover: </span>
                      {script[st.key]}
                    </p>
                  </div>

                  {/* Side-by-Side: Reference Image -> Paste Result */}
                  <div className="grid grid-cols-1 md:grid-cols-[1fr_auto_1fr] gap-4 items-start pt-1">
                    {/* Left: Exact Reference Image to Upload to Gemini */}
                    <div className="space-y-2.5">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-[var(--color-ink)]">
                          1. Reference image sent to editor
                        </span>
                      </div>
                      <div className="relative aspect-video w-full rounded-md overflow-hidden border border-[var(--color-hairline-strong)] bg-black/40">
                        <img
                          src={refUrl}
                          alt={`Reference image to upload into Gemini for Stage ${st.stage}`}
                          referrerPolicy="no-referrer"
                          className={`w-full h-full object-cover ${hasExactPrev ? '' : 'opacity-75'}`}
                        />
                        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 via-black/45 to-transparent px-3 py-2">
                          <p className="text-[11px] font-medium text-white truncate">
                            {refCaption}
                          </p>
                        </div>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() => void handleCopyReferenceImage(st.stage, refUrl)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                        >
                          {isRefCopied ? (
                            <Check className="w-3.5 h-3.5 text-[var(--color-accent)]" aria-hidden="true" />
                          ) : (
                            <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                          )}
                          {isRefCopied ? 'Image Copied' : 'Copy Image'}
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            void handleDownloadReferenceImage(st.stage, refUrl, refFilename)
                          }
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                        >
                          <Download className="w-3.5 h-3.5" aria-hidden="true" />
                          Save Ref
                        </button>
                      </div>
                    </div>

                    {/* Visual flow arrow (desktop) */}
                    <div className="hidden md:flex items-center justify-center pt-20 text-[var(--color-ink-subtle)]">
                      <ArrowRight className="w-5 h-5" aria-hidden="true" />
                    </div>

                    {/* Right: Paste Generated Image Here */}
                    <div className="space-y-2.5">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-[var(--color-ink)]">
                          2. Generated result (feeds next stage)
                        </span>
                      </div>

                      <input
                        ref={(el) => {
                          fileInputRefs.current[st.stage] = el;
                        }}
                        type="file"
                        accept="image/png,image/jpeg,image/webp"
                        className="sr-only"
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (file) void ingestFileForStage(st.stage, file);
                          e.target.value = '';
                        }}
                      />

                      <div
                        role="button"
                        tabIndex={0}
                        aria-label={`Paste or drop generated image for Stage ${st.stage}`}
                        onFocus={() => setFocusedStage(st.stage)}
                        onBlur={() => setFocusedStage((curr) => (curr === st.stage ? null : curr))}
                        onPaste={(e) => void handleZonePaste(st.stage, e)}
                        onDragOver={(e) => {
                          e.preventDefault();
                          setDragOverStage(st.stage);
                        }}
                        onDragLeave={() => setDragOverStage(null)}
                        onDrop={(e) => void handleZoneDrop(st.stage, e)}
                        onClick={() => {
                          if (!pastedUrl) {
                            fileInputRefs.current[st.stage]?.click();
                          }
                        }}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            fileInputRefs.current[st.stage]?.click();
                          }
                        }}
                        className={`relative aspect-video w-full rounded-md overflow-hidden border border-dashed flex flex-col items-center justify-center text-center transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-accent)] ${
                          pastedUrl
                            ? 'border-transparent bg-black/40 cursor-default'
                            : isDrag || isFocused
                            ? 'border-[var(--color-accent)] bg-[var(--color-accent)]/10 cursor-pointer'
                            : 'border-[var(--color-hairline-strong)] bg-[var(--color-canvas)] hover:border-[var(--color-accent)]/70 cursor-pointer'
                        }`}
                      >
                        {pastedUrl ? (
                          <img
                            src={pastedUrl}
                            alt={`Generated result for Stage ${st.stage}: ${st.title}`}
                            referrerPolicy="no-referrer"
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <div className="px-5 py-4 space-y-1.5">
                            <ImagePlus
                              className="w-6 h-6 text-[var(--color-accent)] mx-auto"
                              aria-hidden="true"
                            />
                            <p className="text-xs font-semibold text-[var(--color-ink)]">
                              Click &amp; press Ctrl+V
                            </p>
                            <p className="text-[11px] text-[var(--color-ink-muted)]">
                              Paste, drop an image, or click to upload
                            </p>
                          </div>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() => void handleClipboardButtonPaste(st.stage)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                        >
                          <ClipboardPaste className="w-3.5 h-3.5" aria-hidden="true" />
                          Paste
                        </button>
                        <button
                          type="button"
                          onClick={() => fileInputRefs.current[st.stage]?.click()}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                        >
                          <Upload className="w-3.5 h-3.5" aria-hidden="true" />
                          {pastedUrl ? 'Replace' : 'Upload'}
                        </button>
                        {pastedUrl && (
                          <>
                            <button
                              type="button"
                              onClick={() => handleDownloadStageImage(st.stage, pastedUrl)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] transition-colors whitespace-nowrap shrink-0"
                            >
                              <Download className="w-3.5 h-3.5" aria-hidden="true" />
                              Save
                            </button>
                            <button
                              type="button"
                              aria-label={`Remove Stage ${st.stage} image`}
                              onClick={() => onClearStageImage(st.stage)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-[var(--color-hairline)] text-xs text-[var(--color-ink-muted)] hover:text-red-300 hover:border-red-400/40 transition-colors ml-auto whitespace-nowrap shrink-0"
                            >
                              <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      </main>

      {/* Compact Bottom Action Bar */}
      <footer className="shrink-0 border-t border-[var(--color-hairline)] bg-[var(--color-surface)] px-3.5 sm:px-8 py-2.5 sm:py-3">
        <div className="max-w-5xl mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-2 sm:gap-3">
          <p className="text-[11px] sm:text-xs text-[var(--color-ink-muted)] tabular-nums leading-snug">
            <span className="font-semibold text-[var(--color-ink)] whitespace-nowrap">
              {pastedCount}/{RECIPE_STAGE_COUNT} images ready
            </span>
            <span className="hidden sm:inline mx-2" aria-hidden="true">·</span>
            <span className="hidden sm:inline">
              {pastedCount === RECIPE_STAGE_COUNT
                ? 'Ready to build the complete 8-stage makeover.'
                : 'Missing stages automatically carry forward your previous image.'}
            </span>
          </p>

          <div className="grid grid-cols-3 sm:flex sm:flex-wrap items-center gap-2 sm:gap-2.5 shrink-0">
            <button
              type="button"
              onClick={() => void handleDownloadPipelineZip()}
              disabled={zipBusy}
              className="inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-3.5 py-2 rounded-md border border-[var(--color-hairline-strong)] text-xs font-medium text-[var(--color-ink)] hover:border-[var(--color-accent)] disabled:opacity-60 transition-colors whitespace-nowrap shrink-0"
            >
              <FolderArchive className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
              <span className="sm:hidden">{zipBusy ? 'Packing…' : 'ZIP'}</span>
              <span className="hidden sm:inline">{zipBusy ? 'Packing ZIP…' : 'Download ZIP Pack'}</span>
            </button>
            <button
              type="button"
              onClick={() => handleBuild(true)}
              className="inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-3.5 py-2 rounded-md border border-[var(--color-accent)] text-xs font-semibold text-[var(--color-accent)] hover:bg-[var(--color-accent)]/10 transition-colors whitespace-nowrap shrink-0"
            >
              <Play className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
              <span className="sm:hidden">Preview</span>
              <span className="hidden sm:inline">Play Preview</span>
            </button>
            <button
              type="button"
              onClick={() => handleBuild(false)}
              className="inline-flex items-center justify-center gap-1.5 px-2.5 sm:px-4 py-2 rounded-md bg-[var(--color-accent)] text-[var(--color-accent-ink)] hover:bg-[var(--color-accent-hover)] text-xs font-semibold transition-colors whitespace-nowrap shrink-0"
            >
              <Check className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
              <span className="sm:hidden">Build</span>
              <span className="hidden sm:inline">Build &amp; Open Studio</span>
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
