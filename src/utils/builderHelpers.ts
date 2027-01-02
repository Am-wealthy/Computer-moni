import type {
  DrawnRecipe,
  RecipeScript,
  RecipeStagePrompt,
} from '../data/designEngine';
import {
  FINAL_RECIPE_STAGE_INDEX,
  RECIPE_STAGE_COUNT,
} from '../data/designEngine';
import type { MakeoverScene, RoomProject } from '../types/studio';

export interface BuilderDraft {
  id: string;
  recipe: DrawnRecipe;
  stages: RecipeStagePrompt[];
  script: RecipeScript;
  pastedImages: Record<number, string>;
  customBaseImage?: string;
  promptOverrides?: Record<number, string>;
  updatedAt: string;
}

export interface PollinationsModelOption {
  id: string;
  label: string;
  note: string;
}

export const POLLINATIONS_EDIT_MODELS: readonly PollinationsModelOption[] = [
  {
    id: 'black-forest-labs/flux.1-kontext-pro',
    label: 'FLUX.1 Kontext Pro',
    note: 'Best consistency',
  },
  {
    id: 'black-forest-labs/flux.2-klein-4b',
    label: 'FLUX.2 Klein 4B',
    note: 'Fast & low-cost',
  },
  {
    id: 'microsoft/mai-image-2.7-flash',
    label: 'MAI Image 2.7 Flash',
    note: 'Ultra-fast',
  },
] as const;

export const DEFAULT_POLLINATIONS_MODEL = POLLINATIONS_EDIT_MODELS[0].id;

export const PRESERVATION_LOCK_SUFFIX =
  'Keep everything else in the reference image—architecture, lighting, camera angle, and all existing objects—completely unchanged.';

export function formatStagePromptForCopy(stage: RecipeStagePrompt): string {
  return `${stage.positive}\nAvoid: ${stage.negative}`;
}

export function getEffectiveStagePrompt(
  stage: RecipeStagePrompt,
  promptOverrides?: Record<number, string>
): string {
  const override = promptOverrides?.[stage.stage];
  if (typeof override === 'string' && override.trim().length > 0) {
    return override.trim();
  }
  return formatStagePromptForCopy(stage);
}

export function buildPreservationEditPrompt(rawPrompt: string): string {
  const cleaned = rawPrompt.trim();
  if (!cleaned) return '';
  if (
    /keep\s+(everything|all)\s+else|completely\s+unchanged|without\s+changing\s+(anything|any\s+other)/i.test(
      cleaned
    )
  ) {
    return cleaned;
  }
  const sep = /[.!?]$/.test(cleaned) ? ' ' : '. ';
  return `${cleaned}${sep}${PRESERVATION_LOCK_SUFFIX}`;
}

export function countPastedStages(
  pastedImages: Record<number, string>,
  totalStages: number = RECIPE_STAGE_COUNT
): number {
  let count = 0;
  for (let i = 0; i < totalStages; i++) {
    const val = pastedImages[i];
    if (typeof val === 'string' && val.trim().length > 0) count++;
  }
  return count;
}

export function getImageExtFromDataUrl(dataUrl: string): string {
  const match = /^data:image\/([a-zA-Z0-9+.-]+);/i.exec(dataUrl);
  if (!match) return 'png';
  const subtype = match[1].toLowerCase();
  if (subtype === 'jpeg') return 'jpg';
  if (subtype === 'webp') return 'webp';
  if (subtype === 'png') return 'png';
  return 'png';
}

export function getStageDownloadFilename(stageNum: number, dataUrl?: string): string {
  const ext = dataUrl ? getImageExtFromDataUrl(dataUrl) : 'png';
  return `stage_${stageNum}.${ext}`;
}

export function buildRecipeJsonPayload(
  recipe: DrawnRecipe,
  stages: RecipeStagePrompt[],
  script: RecipeScript
) {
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

export function buildPipelineGeminiBrief(
  recipe: DrawnRecipe,
  stages: RecipeStagePrompt[],
  script: RecipeScript,
  baseFilename: string
): string {
  const lines: string[] = [
    '=== INSTRUCTIONS FOR GEMINI (READ FIRST) ===',
    'The user uploaded this entire ZIP archive directly to you so they do NOT have to copy-paste prompts.',
    'Do NOT summarize these files and do NOT ask the user to read or paste anything.',
    'Start generating Stage 0 immediately!',
    '',
    'YOUR TASK:',
    `Generate ${RECIPE_STAGE_COUNT} sequential photorealistic interior makeover images for recipe ${recipe.recipeCode}`,
    `(${recipe.room.roomType}, Room ID #${recipe.imageId}).`,
    'Keep 100% of the exact room architecture, camera angle, windows, doors, ceiling, and flooring consistent across every stage.',
    '',
    'FILES INSIDE THIS ZIP:',
    `- ${baseFilename}  --> USE THIS exact image as the input photo for Stage 0.`,
    '- recipe.json       --> IGNORE (the user\'s video stitcher needs this untouched).',
    '- OPEN_ME.html      --> IGNORE (duplicate human checklist).',
    '',
    'HOW TO RESPOND:',
    `1. Start RIGHT NOW by editing \`${baseFilename}\` using the STAGE 0/${FINAL_RECIPE_STAGE_INDEX} prompt below.`,
    `2. Label EVERY generated image clearly with its exact target filename (stage_0.png through stage_${FINAL_RECIPE_STAGE_INDEX}.png).`,
    `3. If you can only output ONE image per turn, output the current stage image now and end with: "Ready — reply 'next' for Stage X/${FINAL_RECIPE_STAGE_INDEX} (stage_X.png)."`,
    `4. For Stage 1 through Stage ${FINAL_RECIPE_STAGE_INDEX}, ALWAYS edit directly on top of the previous stage's generated image so every earlier upgrade stays intact.`,
    '',
    '='.repeat(72),
  ];

  for (const st of stages) {
    const inputName =
      st.stage === 0 ? baseFilename : `stage_${st.stage - 1}.png (your previous generated image)`;
    lines.push(
      '',
      `STAGE ${st.stage}/${FINAL_RECIPE_STAGE_INDEX} — ${st.title} (${st.actionType})`,
      `INPUT IMAGE:  ${inputName}`,
      `OUTPUT LABEL: stage_${st.stage}.png`,
      `EDIT PROMPT:  ${st.positive}`,
      `AVOID:        ${st.negative}`,
      `VOICEOVER CONTEXT (do NOT render as text): ${script[st.key]}`
    );
  }
  lines.push('');
  return lines.join('\n');
}

export function resolveFallbackImageForStage(
  stageNum: number,
  pastedImages: Record<number, string>,
  baseRoomImageUrl: string
): string {
  for (let i = stageNum; i >= 0; i--) {
    const img = pastedImages[i];
    if (typeof img === 'string' && img.trim().length > 0) return img;
  }
  return baseRoomImageUrl;
}

export function buildProjectFromBuilder(
  recipe: DrawnRecipe,
  stages: RecipeStagePrompt[],
  script: RecipeScript,
  pastedImages: Record<number, string>,
  nowIso: string = new Date().toISOString(),
  customBaseImage?: string
): RoomProject {
  const effectiveBaseUrl =
    typeof customBaseImage === 'string' && customBaseImage.trim().length > 0
      ? customBaseImage
      : recipe.room.imageUrl;

  const scenes: MakeoverScene[] = stages.map((st, idx) => {
    const imageUrl = resolveFallbackImageForStage(
      st.stage,
      pastedImages,
      effectiveBaseUrl
    );
    const nextStage = stages[idx + 1];
    const line = script[st.key] || '';
    return {
      id: `builder-${recipe.recipeCode.toLowerCase()}-s${st.stage}`,
      title: st.title,
      summary: `${st.actionType} · Stage ${st.stage}/${FINAL_RECIPE_STAGE_INDEX}`,
      imageUrl,
      imageAlt: `${recipe.room.roomType} — Stage ${st.stage}: ${st.title}`,
      introLine: line,
      applyTransitionNote: nextStage
        ? `Next up: ${nextStage.title} (${nextStage.actionType}).`
        : 'Final reveal complete — subscribe for the next makeover.',
      durationSec: st.stage === 0 || st.stage === FINAL_RECIPE_STAGE_INDEX ? 8 : 6,
      pointers: [],
      isBase: st.stage === 0,
      isFinal: st.stage === FINAL_RECIPE_STAGE_INDEX,
    };
  });

  return {
    id: `proj-${recipe.recipeCode.toLowerCase()}`,
    title: `${recipe.room.roomType} (${recipe.recipeCode})`,
    archetype: recipe.room.roomType.toLowerCase().includes('bed') ? 'bedroom' : 'living',
    subtitle: `${recipe.poolA.name} · ${recipe.poolB.name} · ${recipe.poolE.name}`,
    targetAudience: 'Homeowners & short-form makeover viewers',
    colorPalette: ['#171921', '#D99B26', '#E5E7EB', '#34D399'],
    updatedAt: nowIso,
    scenes,
  };
}

export function dataUrlToUint8Array(dataUrl: string): Uint8Array | null {
  const commaIdx = dataUrl.indexOf(',');
  if (commaIdx === -1) return null;
  const header = dataUrl.slice(0, commaIdx);
  const body = dataUrl.slice(commaIdx + 1);
  if (!header.includes(';base64')) return null;
  const binary = atob(body);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

export function readFileAsDataUrl(file: File | Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        resolve(reader.result);
      } else {
        reject(new Error('Could not read image data.'));
      }
    };
    reader.onerror = () => reject(reader.error ?? new Error('Failed to read image.'));
    reader.readAsDataURL(file);
  });
}
