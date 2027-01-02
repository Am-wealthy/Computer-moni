import { ROOM_LIBRARY, type RoomLibraryItem } from './roomLibrary';

export interface DesignPoolOption {
  code: string;
  name: string;
  detail: string;
  wallFinish?: string;
  fabricDetail?: string;
}

export interface DrawnRecipe {
  recipeCode: string;
  imageId: number;
  room: RoomLibraryItem;
  poolA: DesignPoolOption;
  poolB: DesignPoolOption;
  poolC: DesignPoolOption;
  poolD: DesignPoolOption;
  poolE: DesignPoolOption;
  seed: number;
  denoisingStrength: number;
}

export type RecipeStageKey =
  | 'stage_0'
  | 'stage_1'
  | 'stage_2'
  | 'stage_3'
  | 'stage_4'
  | 'stage_5'
  | 'stage_6'
  | 'stage_7';

export interface RecipeStagePrompt {
  stage: number;
  key: RecipeStageKey;
  title: string;
  actionType: string;
  positive: string;
  negative: string;
  denoisingStrength: number;
  verifyHint: string;
}

export type RecipeScript = Record<RecipeStageKey, string>;

export const RECIPE_STAGE_COUNT = 8;
export const FINAL_RECIPE_STAGE_INDEX = RECIPE_STAGE_COUNT - 1;

export const POOL_A_PALETTES: DesignPoolOption[] = [
  {
    code: 'P1',
    name: 'Champagne & Charcoal',
    wallFinish: 'smooth matte off-white walls',
    fabricDetail: 'crisp white and charcoal sofa/bed cushions, throw blanket, and floor-length soft champagne window drapes',
    detail: 'Smooth matte off-white walls, crisp white and charcoal fabrics, floor-length soft champagne drapes',
  },
  {
    code: 'P2',
    name: 'Warm Japandi',
    wallFinish: 'warm beige limewash matte walls',
    fabricDetail: 'oatmeal linen sofa/bed cushions, textured throw blanket, and sheer ivory window curtains',
    detail: 'Warm beige limewash walls, oatmeal linen fabrics, sheer ivory curtains',
  },
  {
    code: 'P3',
    name: 'Emerald & Slate',
    wallFinish: 'soft warm grey matte walls',
    fabricDetail: 'cream fabrics with deep emerald green throw pillows and blanket, and light grey window drapes',
    detail: 'Soft warm grey walls, cream fabrics with deep emerald green throw pillows and blanket, light grey drapes',
  },
  {
    code: 'P4',
    name: 'Terracotta & Sand',
    wallFinish: 'warm sand-cream matte plaster walls',
    fabricDetail: 'sand-colored sofa/bed upholstery, burnt terracotta throw pillows and draped throw blanket, and beige window curtains',
    detail: 'Warm sand-cream walls, sand-colored upholstery, burnt terracotta accent pillows and throw, beige curtains',
  },
  {
    code: 'P5',
    name: 'Sage & Alabaster',
    wallFinish: 'crisp warm white matte walls',
    fabricDetail: 'muted sage green throw pillows, cozy throw blanket, and warm alabaster linen window drapes',
    detail: 'Crisp white walls, muted sage green textiles, warm alabaster linen drapes',
  },
  {
    code: 'P6',
    name: 'Navy & Warm Taupe',
    wallFinish: 'warm taupe matte walls',
    fabricDetail: 'crisp white and deep navy blue throw pillows, cozy blanket, and soft cream window curtains',
    detail: 'Warm taupe walls, crisp white and deep navy blue fabrics, soft cream curtains',
  },
];

export const POOL_B_FURNITURE: DesignPoolOption[] = [
  {
    code: 'F1',
    name: 'Sleek White Minimalist',
    detail: 'matte white handleless modern furniture with clean lines',
  },
  {
    code: 'F2',
    name: 'Light Natural Oak',
    detail: 'Scandinavian-style light oak wood furniture with tapered legs',
  },
  {
    code: 'F3',
    name: 'Rich Walnut & Brass',
    detail: 'mid-century dark walnut wood furniture with brushed brass hardware',
  },
  {
    code: 'F4',
    name: 'Matte Black & Industrial Wood',
    detail: 'matte black metal frames paired with warm rustic wood tops',
  },
  {
    code: 'F5',
    name: 'Woven Rattan & Cream',
    detail: 'modern cream wood furniture with woven rattan cane drawer fronts',
  },
];

export const POOL_C_RUGS: DesignPoolOption[] = [
  {
    code: 'R1',
    name: 'Plush Cream Shaggy Rug',
    detail: 'plush high-pile cream shaggy area rug anchoring the room',
  },
  {
    code: 'R2',
    name: 'Geometric Jute/Sisal Rug',
    detail: 'flatwoven geometric neutral jute and sisal area rug',
  },
  {
    code: 'R3',
    name: 'Vintage Persian Neutral Rug',
    detail: 'vintage faded Persian-style muted neutral area rug',
  },
  {
    code: 'R4',
    name: 'Moroccan Berber Wool Rug',
    detail: 'textured Moroccan Berber wool rug with subtle diamond lines',
  },
];

export const POOL_D_WALL_STYLING: DesignPoolOption[] = [
  {
    code: 'W1',
    name: 'Gallery Frame Trio',
    detail: 'a symmetrical set of 3 matching thin black-framed minimalist abstract art prints mounted neatly on the main wall above the bed or sofa',
  },
  {
    code: 'W2',
    name: 'Statement Frame & Floating Shelf',
    detail: 'one large warm-oak framed botanical artwork paired with a sleek floating wooden wall shelf holding small ceramic vases and trailing ivy',
  },
  {
    code: 'W3',
    name: 'Gold-Framed Duo & Round Mirror',
    detail: 'two brushed-gold framed modern neutral art pieces flanking a stylish round decorative wall mirror',
  },
  {
    code: 'W4',
    name: 'Oversized Canvas & Photo Grid',
    detail: 'a large textured neutral canvas centerpiece accented by a neat grid of small polaroid-style aesthetic photo frames',
  },
  {
    code: 'W5',
    name: 'Woven Wall Basket & Frame Combo',
    detail: 'a curated cluster of textured boho-modern woven wall decor pieces alongside two warm wooden picture frames',
  },
];

export const POOL_E_LIGHTING_DECOR: DesignPoolOption[] = [
  {
    code: 'L1',
    name: 'Fairy String Lights & Ceramic Lamp',
    detail: 'warm golden fairy wire string lights draped delicately along the headboard or sofa wall and curtain rod, turned ON and glowing brightly, paired with a glowing ceramic globe lamp and stacked aesthetic books on the side table',
  },
  {
    code: 'L2',
    name: 'Warm LED Backlight & Gold Dome Lamp',
    detail: 'soft warm-amber hidden LED strip glow turned ON behind the headboard or main furniture, a brushed brass mushroom dome lamp glowing warmly, and a tall potted indoor fiddle-leaf fig plant',
  },
  {
    code: 'L3',
    name: 'Curtain Fairy Lights & Hanging Pendant',
    detail: 'cascading warm white fairy wire lights woven through the sheer window drapes and turned ON, a modern hanging pendant light glowing warmly, and a textured throw blanket draped across the corner',
  },
  {
    code: 'L4',
    name: 'Wrapped Fairy Lights & Pleated Lamp',
    detail: 'delicate warm copper-wire fairy lights wrapped around a tall indoor plant and headboard or seating frame and turned ON, paired with a glowing pleated-shade table lamp and scented candle tray',
  },
  {
    code: 'L5',
    name: 'Gold Wall Sconces & Mirrored Tray',
    detail: 'modern warm-glowing gold wall sconces mounted beside the wall frames and turned ON, a decorative mirrored tray with lit candles and a small vase on the table, and plush accent cushions',
  },
  {
    code: 'L6',
    name: 'Statement Pendant & Layered Lamps',
    detail: 'a statement woven or modern ceiling pendant light casting warm ambient glow, a sleek side-table lamp turned ON, and lush trailing pothos greenery on a corner stand',
  },
];

const OPENING_HOOKS: string[] = [
  'Wait until you see this {room} go from outdated to {palette} luxury.',
  'One {room}, seven fast upgrades, and a completely new {palette} glow.',
  'Watch us rebuild this {room} into a cozy {palette} retreat step by step.',
  'Can we turn this {room} into {palette} magazine perfection step by step?',
  'Stop scrolling—this {room} is about to get the ultimate {palette} makeover.',
  "You won't believe it's the same {room} once the {lights} turn on.",
];

const BASE_NEGATIVE_TAIL =
  'watermark, text overlay, logo, unlit dark lamps, floating crooked frames, distorted furniture, warped walls, blurry, low quality';

export const TOTAL_UNIQUE_RECIPES =
  ROOM_LIBRARY.length *
  POOL_A_PALETTES.length *
  POOL_B_FURNITURE.length *
  POOL_C_RUGS.length *
  POOL_D_WALL_STYLING.length *
  POOL_E_LIGHTING_DECOR.length;

const RECIPE_HISTORY_STORAGE_KEY = 'framestage_recipe_history_v1';

interface RecipeHistoryState {
  usedCodes: string[];
  remainingImageIds: number[];
  lastImageId: number | null;
}

function readHistory(): RecipeHistoryState {
  try {
    const raw = localStorage.getItem(RECIPE_HISTORY_STORAGE_KEY);
    if (!raw) return { usedCodes: [], remainingImageIds: [], lastImageId: null };
    const parsed = JSON.parse(raw) as Partial<RecipeHistoryState>;
    return {
      usedCodes: Array.isArray(parsed.usedCodes) ? parsed.usedCodes.filter((c) => typeof c === 'string') : [],
      remainingImageIds: Array.isArray(parsed.remainingImageIds)
        ? parsed.remainingImageIds.filter((n) => typeof n === 'number')
        : [],
      lastImageId: typeof parsed.lastImageId === 'number' ? parsed.lastImageId : null,
    };
  } catch {
    return { usedCodes: [], remainingImageIds: [], lastImageId: null };
  }
}

function saveHistory(state: RecipeHistoryState): void {
  try {
    localStorage.setItem(RECIPE_HISTORY_STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Ignore storage quota errors
  }
}

export function getUsedRecipeCount(): number {
  return readHistory().usedCodes.length;
}

export function formatRecipeCode(
  imageId: number,
  p: string,
  f: string,
  r: string,
  w: string,
  l: string,
): string {
  return `IMG${String(imageId).padStart(2, '0')}-${p}-${f}-${r}-${w}-${l}`;
}

function pickRandom<T>(items: T[]): T {
  return items[Math.floor(Math.random() * items.length)];
}

export function drawUniqueRecipe(preferredRoomId?: string | null): DrawnRecipe {
  const history = readHistory();
  const usedSet = new Set(history.usedCodes);
  const indexedRooms = ROOM_LIBRARY.map((room, idx) => ({ room, imageId: idx + 1 }));
  const byId = new Map(indexedRooms.map((entry) => [entry.imageId, entry.room]));
  const byRoomId = new Map(indexedRooms.map((entry) => [entry.room.id, entry.imageId]));

  let remaining = history.remainingImageIds.filter((id) => byId.has(id));
  let imageId: number;

  if (preferredRoomId && byRoomId.has(preferredRoomId)) {
    imageId = byRoomId.get(preferredRoomId)!;
    remaining = remaining.filter((id) => id !== imageId);
  } else {
    if (remaining.length === 0) {
      remaining = indexedRooms.map((r) => r.imageId);
      for (let i = remaining.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [remaining[i], remaining[j]] = [remaining[j], remaining[i]];
      }
      if (remaining.length > 1 && remaining[0] === history.lastImageId) {
        const swap = 1 + Math.floor(Math.random() * (remaining.length - 1));
        [remaining[0], remaining[swap]] = [remaining[swap], remaining[0]];
      }
    }
    imageId = remaining.shift()!;
  }

  const room = byId.get(imageId)!;
  let chosen:
    | {
        code: string;
        pa: DesignPoolOption;
        pb: DesignPoolOption;
        pc: DesignPoolOption;
        pd: DesignPoolOption;
        pe: DesignPoolOption;
      }
    | null = null;

  for (let i = 0; i < 500; i++) {
    const pa = pickRandom(POOL_A_PALETTES);
    const pb = pickRandom(POOL_B_FURNITURE);
    const pc = pickRandom(POOL_C_RUGS);
    const pd = pickRandom(POOL_D_WALL_STYLING);
    const pe = pickRandom(POOL_E_LIGHTING_DECOR);
    const code = formatRecipeCode(imageId, pa.code, pb.code, pc.code, pd.code, pe.code);
    if (!usedSet.has(code)) {
      chosen = { code, pa, pb, pc, pd, pe };
      break;
    }
  }

  if (!chosen) {
    outer: for (const pa of POOL_A_PALETTES) {
      for (const pb of POOL_B_FURNITURE) {
        for (const pc of POOL_C_RUGS) {
          for (const pd of POOL_D_WALL_STYLING) {
            for (const pe of POOL_E_LIGHTING_DECOR) {
              const code = formatRecipeCode(imageId, pa.code, pb.code, pc.code, pd.code, pe.code);
              if (!usedSet.has(code)) {
                chosen = { code, pa, pb, pc, pd, pe };
                break outer;
              }
            }
          }
        }
      }
    }
  }

  if (!chosen) {
    const pa = pickRandom(POOL_A_PALETTES);
    const pb = pickRandom(POOL_B_FURNITURE);
    const pc = pickRandom(POOL_C_RUGS);
    const pd = pickRandom(POOL_D_WALL_STYLING);
    const pe = pickRandom(POOL_E_LIGHTING_DECOR);
    chosen = {
      code: formatRecipeCode(imageId, pa.code, pb.code, pc.code, pd.code, pe.code),
      pa,
      pb,
      pc,
      pd,
      pe,
    };
  }

  const seed = 1 + Math.floor(Math.random() * 2_147_482_999);
  const denoisingStrength = Number((0.45 + Math.random() * 0.15).toFixed(2));

  saveHistory({
    usedCodes: usedSet.has(chosen.code) ? history.usedCodes : [...history.usedCodes, chosen.code],
    remainingImageIds: remaining,
    lastImageId: imageId,
  });

  return {
    recipeCode: chosen.code,
    imageId,
    room,
    poolA: chosen.pa,
    poolB: chosen.pb,
    poolC: chosen.pc,
    poolD: chosen.pd,
    poolE: chosen.pe,
    seed,
    denoisingStrength,
  };
}

export function buildStagePrompts(recipe: DrawnRecipe): RecipeStagePrompt[] {
  const { room, poolA: pa, poolB: pb, poolC: pc, poolD: pd, poolE: pe, denoisingStrength: strength } = recipe;
  const neg = `${room.issuesToFix}, ${BASE_NEGATIVE_TAIL}`;
  const wallFinish = pa.wallFinish ?? pa.detail;
  const fabricDetail = pa.fabricDetail ?? pa.detail;

  return [
    {
      stage: 0,
      key: 'stage_0',
      title: 'Clean Slate',
      actionType: 'Cleanup & Prep',
      positive:
        "Keep 100% of the room's exact structure, camera angle, windows, doors, TV, ceiling, and flooring completely unchanged. Seamlessly remove all watermarks, logos, loose clutter, cords, remotes, and mess while preserving natural realistic lighting and textures.",
      negative: neg,
      denoisingStrength: Number(Math.max(0.45, Math.min(0.5, strength)).toFixed(2)),
      verifyHint: 'watermarks and loose clutter removed cleanly',
    },
    {
      stage: 1,
      key: 'stage_1',
      title: 'Paint & Walls',
      actionType: 'Wall Refresh',
      positive: `Keep all previous stage cleanup plus the exact room architecture, window placement, doors, TV, ceiling layout, flooring, furniture layout, and camera angle completely unchanged. Repaint ONLY the wall surfaces to ${wallFinish} (${pa.name} palette) — do NOT paint doors, furniture, TV, or ceiling. Replace any loud wallpaper or mismatched wall colors with a refined matte finish.`,
      negative: neg,
      denoisingStrength: strength,
      verifyHint: `walls refreshed into ${pa.name} matte finish`,
    },
    {
      stage: 2,
      key: 'stage_2',
      title: pa.name,
      actionType: 'Curtains & Fabrics',
      positive: `Keep the EXACT wall paint color (${wallFinish}) from Stage 1 completely unchanged — DO NOT repaint the walls. Keep the exact room architecture, doors, TV, ceiling, flooring, and camera angle completely unchanged. Upgrade fabrics with: ${fabricDetail}. STRICT PLACEMENT RULES: place throw pillows and blankets ONLY on the sofa, armchair, or bed — NEVER on TV consoles or tables. Hang curtains ONLY on existing windows — NEVER over solid doors or blank walls.`,
      negative: neg,
      denoisingStrength: strength,
      verifyHint: `curtains and main fabrics coordinated to ${pa.name}`,
    },
    {
      stage: 3,
      key: 'stage_3',
      title: pb.name,
      actionType: 'Furniture Upgrade',
      positive: `Keep ALL previous transformations (${wallFinish} walls and ${pa.name} fabrics/pillows) plus the exact room architecture, doors, TV screen, and camera angle completely unchanged. Upgrade the coffee table, nightstands, side tables, or TV media console to: ${pb.detail}. Keep the sofa/bed, doors, and wall-mounted TV intact and unwarped with realistic shadows.`,
      negative: neg,
      denoisingStrength: strength,
      verifyHint: `upgraded ${pb.name} furniture piece cleanly rendered`,
    },
    {
      stage: 4,
      key: 'stage_4',
      title: pc.name,
      actionType: 'Floor Rug Layer',
      positive: `Keep ALL previous transformations (${wallFinish} walls, ${pa.name} fabrics, and ${pb.name} furniture) plus the exact room architecture, doors, TV, and camera angle completely unchanged. Lay a large properly sized ${pc.detail} neatly centered beneath the coffee table and front legs of the sofa (or under the bed). NEVER place a tiny rug directly in front of a doorway.`,
      negative: neg,
      denoisingStrength: Number(Math.min(0.58, Math.max(0.46, strength)).toFixed(2)),
      verifyHint: `floor rug (${pc.name}) clearly centered on the seating floor`,
    },
    {
      stage: 5,
      key: 'stage_5',
      title: pd.name,
      actionType: 'Wall Frames & Art',
      positive: `Keep ALL previous transformations (${wallFinish} walls, ${pa.name} fabrics, ${pb.name} furniture, and ${pc.name}) plus the exact room architecture, doors, TV screen, and camera angle completely unchanged. Mount ${pd.detail} cleanly level on EMPTY wall space (above the sofa or bare wall panel). NEVER cover, block, or replace the wall-mounted TV or doors.`,
      negative: neg,
      denoisingStrength: Number(Math.min(0.58, Math.max(0.47, strength + 0.02)).toFixed(2)),
      verifyHint: `wall styling (${pd.name}) mounted on bare wall without covering TV`,
    },
    {
      stage: 6,
      key: 'stage_6',
      title: 'Glowing Lights',
      actionType: 'Fairy Lights & Lamps',
      positive: `Keep ALL previous transformations (${wallFinish} walls, ${pa.name} fabrics, ${pb.name} furniture, ${pc.name}, and ${pd.name}) plus the exact room architecture, doors, TV, and camera angle completely unchanged. Install and TURN ON warm golden lighting from: ${pe.detail}. STRICT PLACEMENT: hang fairy lights neatly along curtains, window frames, headboard, or wall art — NEVER wrap wires around floor speakers, TV screens, or entry doors. Every lamp and light must glow warmly.`,
      negative: neg,
      denoisingStrength: Number(Math.min(0.6, Math.max(0.5, strength + 0.04)).toFixed(2)),
      verifyHint: `glowing lights (${pe.name}) visibly turned on`,
    },
    {
      stage: 7,
      key: 'stage_7',
      title: 'Final Cozy Reveal',
      actionType: 'Styling & Reveal',
      positive: `Keep ALL previous transformations (${wallFinish} walls, ${pa.name} fabrics, ${pb.name} furniture, ${pc.name}, ${pd.name}, and glowing ${pe.name}) plus the exact room architecture, doors, TV, and camera angle completely unchanged. Finish the room with clearly visible editorial styling: lush potted indoor greenery in the corner, styled ceramic tray with stacked books and lit candles on the coffee table (or console), neatly arranged throw pillows on the seating, and rich golden ambient evening glow showcasing all three layers clearly — (1) FLOOR RUG: ${pc.detail}; (2) WALL FRAMES: ${pd.detail}; (3) GLOWING LIGHTS: ${pe.detail}.`,
      negative: neg,
      denoisingStrength: Number(Math.min(0.56, Math.max(0.45, strength)).toFixed(2)),
      verifyHint: `final reveal with floor rug (${pc.name}), wall frames (${pd.name}), and glowing lights (${pe.name})`,
    },
  ];
}

export function buildFallbackRecipeScript(recipe: DrawnRecipe): RecipeScript {
  const roomName = recipe.room.roomType.toLowerCase();
  const pa = recipe.poolA.name;
  const pb = recipe.poolB.name;
  const pc = recipe.poolC.name;
  const pd = recipe.poolD.name;
  const pe = recipe.poolE.name;
  const hook = pickRandom(OPENING_HOOKS)
    .replace('{room}', roomName)
    .replace('{palette}', pa.toLowerCase())
    .replace('{lights}', pe.toLowerCase());

  return {
    stage_0: hook,
    stage_1: `First, we refresh the walls in smooth ${pa} tones.`,
    stage_2: `Next, we coordinate the fabrics and pillows in ${pa}.`,
    stage_3: `Then we swap the dated tables for sleek ${pb} furniture.`,
    stage_4: `Now we center a ${pc} beneath the main seating area.`,
    stage_5: `On the open wall, we mount the ${pd} for instant balance.`,
    stage_6: `Here comes the magic—we turn on the ${pe}.`,
    stage_7: `Final greenery, styled tray, and cozy glow complete this ${pa} reveal. Subscribe for the next makeover!`,
  };
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function buildEasyHtmlGuide(
  recipe: DrawnRecipe,
  stages: RecipeStagePrompt[],
  script: RecipeScript,
): string {
  const esc = escapeHtml;
  const baseFilename = recipe.room.imageUrl.split('/').pop() || 'base_room.jpg';
  const absoluteImgNote = recipe.room.imageUrl.startsWith('/')
    ? `Use room photo <strong>${esc(baseFilename)}</strong> (Image ID #${recipe.imageId})`
    : esc(recipe.room.roomType);
  const poolSummary = [
    `A: ${recipe.poolA.name}`,
    `B: ${recipe.poolB.name}`,
    `C: ${recipe.poolC.name}`,
    `D: ${recipe.poolD.name}`,
    `E: ${recipe.poolE.name}`,
  ].join(' · ');

  const cardsHtml = stages
    .map((st) => {
      const uploadName = st.stage === 0 ? baseFilename : `stage_${st.stage - 1}.png`;
      const saveName = `stage_${st.stage}.png`;
      const fullPrompt = `${st.positive}\nAvoid: ${st.negative}`;
      return [
        `<article class="card" data-stage="${st.stage}">`,
        `<div class="card-top">`,
        `<div>`,
        `<div class="step-kicker">STEP ${st.stage + 1} OF ${RECIPE_STAGE_COUNT} · STAGE ${st.stage}/${FINAL_RECIPE_STAGE_INDEX}</div>`,
        `<h2 class="card-title">${esc(st.title)}</h2>`,
        `<div class="card-sub">${esc(st.actionType)}</div>`,
        `</div>`,
        `<label class="done-toggle"><input type="checkbox" class="stage-check" data-stage="${st.stage}" /><span>Done</span></label>`,
        `</div>`,
        `<div class="io-row">`,
        `<div class="io-chip io-upload"><span class="io-label">Upload into Gemini</span><strong>${esc(uploadName)}</strong></div>`,
        `<span class="io-arrow" aria-hidden="true">→</span>`,
        `<div class="io-chip io-save"><span class="io-label">Save result as</span><strong>${esc(saveName)}</strong></div>`,
        `</div>`,
        `<div class="voiceover"><span class="vo-label">Voiceover:</span> ${esc(script[st.key])}</div>`,
        `<pre class="prompt-text">${esc(fullPrompt)}</pre>`,
        `<button type="button" class="btn-copy" data-stage="${st.stage}">Copy Prompt</button>`,
        `</article>`,
      ].join('');
    })
    .join('');

  const storageKeyJson = JSON.stringify(`framestage_manual_done_${recipe.recipeCode}`);

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Makeover Guide — ${esc(recipe.recipeCode)}</title>
  <style>
    :root {
      --bg: #0f1014;
      --surface: #171921;
      --surface-2: #1f222c;
      --border: #2c3140;
      --text: #f3f4f6;
      --muted: #a1a7b5;
      --accent: #f5b942;
      --accent-ink: #111318;
      --ok: #34d399;
      --ok-bg: rgba(52, 211, 153, 0.12);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 20px 14px 56px;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      line-height: 1.5;
    }
    .wrap { max-width: 720px; margin: 0 auto; }
    .header, .card, .howto, .base-note {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px;
      margin-bottom: 14px;
    }
    .howto { background: var(--surface-2); font-size: 14px; }
    .howto strong { color: var(--accent); }
    .howto ol { margin: 6px 0 0; padding-left: 20px; }
    .code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: var(--accent); letter-spacing: 0.06em; }
    h1 { margin: 4px 0 6px; font-size: 24px; line-height: 1.2; }
    .meta, .pools, .base-note { color: var(--muted); font-size: 13px; margin: 0; }
    .pools { margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border); font-size: 12px; }
    .progress-bar-wrap {
      position: sticky; top: 8px; z-index: 10;
      background: rgba(23, 25, 33, 0.96); backdrop-filter: blur(8px);
      border: 1px solid var(--border); border-radius: 12px; padding: 10px 14px; margin-bottom: 16px;
    }
    .progress-top { display: flex; justify-content: space-between; font-size: 13px; font-weight: 600; margin-bottom: 6px; }
    .progress-track { height: 8px; border-radius: 999px; background: #252936; overflow: hidden; }
    .progress-fill { height: 100%; width: 0%; background: var(--ok); transition: width 0.2s ease; }
    .card.is-done { opacity: 0.68; border-color: rgba(52, 211, 153, 0.45); }
    .card-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 12px; }
    .step-kicker { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; color: var(--accent); }
    .card-title { margin: 2px 0 0; font-size: 19px; line-height: 1.25; }
    .card-sub { font-size: 12px; color: var(--muted); }
    .done-toggle {
      display: inline-flex; align-items: center; gap: 7px; padding: 6px 10px;
      border-radius: 8px; border: 1px solid var(--border); background: var(--surface-2);
      font-size: 13px; font-weight: 600; cursor: pointer; flex-shrink: 0;
    }
    .done-toggle input { width: 16px; height: 16px; accent-color: var(--ok); }
    .io-row { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
    .io-chip { flex: 1 1 170px; border-radius: 9px; padding: 8px 11px; font-size: 13px; border: 1px solid var(--border); background: var(--surface-2); }
    .io-save { border-color: rgba(245, 185, 66, 0.45); }
    .io-label { display: block; font-size: 11px; color: var(--muted); margin-bottom: 1px; }
    .io-arrow { color: var(--muted); font-weight: 700; }
    .voiceover {
      font-size: 13px; color: #d8dce6; margin-bottom: 10px; padding: 8px 10px;
      border-left: 3px solid var(--accent); background: rgba(245, 185, 66, 0.06); border-radius: 0 8px 8px 0;
    }
    .vo-label { font-weight: 700; color: var(--accent); }
    .prompt-text {
      margin: 0 0 12px; padding: 12px; border-radius: 10px; background: #0b0c10;
      border: 1px solid #262a36; color: #e5e7eb; font-family: inherit; font-size: 13px;
      white-space: pre-wrap; word-break: break-word;
    }
    .btn-copy {
      width: 100%; border: 0; border-radius: 10px; padding: 12px 16px;
      background: var(--accent); color: var(--accent-ink); font-size: 15px; font-weight: 700; cursor: pointer;
    }
    .btn-copy.copied { background: var(--ok); color: #052e16; }
    .final-box {
      background: var(--ok-bg); border: 1px solid rgba(52, 211, 153, 0.45);
      border-radius: 14px; padding: 18px; margin-top: 20px; font-size: 14px;
    }
    .final-box h2 { margin: 0 0 8px; font-size: 18px; color: var(--ok); }
    .final-box code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; background: rgba(0,0,0,0.35); padding: 2px 5px; border-radius: 5px; font-size: 12.5px; }
  </style>
</head>
<body>
  <div class="wrap">
    <header class="header">
      <div class="code">${esc(recipe.recipeCode)}</div>
      <h1>${esc(recipe.room.roomType)}</h1>
      <p class="meta">Easy Makeover Checklist · Room ID #${recipe.imageId} · ${RECIPE_STAGE_COUNT} Sequential Images (0–${FINAL_RECIPE_STAGE_INDEX})</p>
      <div class="pools">${esc(poolSummary)}</div>
    </header>
    <section class="howto">
      <strong>Super Simple — Just Go Card by Card</strong>
      <ol>
        <li>Open Gemini (or your image editor) in another tab.</li>
        <li>Upload the image shown on each card, tap <strong>Copy Prompt</strong>, paste it in, and save the result with the exact filename shown.</li>
        <li>Tick <strong>Done</strong> on each card so you never lose your spot.</li>
      </ol>
    </section>
    <div class="base-note">Base photo for Stage 0: ${absoluteImgNote}</div>
    <div class="progress-bar-wrap">
      <div class="progress-top"><span>Your Progress</span><span id="progress-label">0 / ${RECIPE_STAGE_COUNT} done</span></div>
      <div class="progress-track"><div class="progress-fill" id="progress-fill"></div></div>
    </div>
    ${cardsHtml}
    <section class="final-box">
      <h2>Final Step: When All ${RECIPE_STAGE_COUNT} Images Are Done</h2>
      <p>Upload <code>stage_0.png</code> through <code>stage_${FINAL_RECIPE_STAGE_INDEX}.png</code> and your downloaded <code>recipe.json</code> (don't edit it — just upload it as-is) into <code>manual_stages/</code> in your GitHub repo.</p>
      <p>Then open GitHub → <strong>Actions → Daily Room Makeover Short → Run workflow</strong>.</p>
    </section>
  </div>
  <script>
    (function () {
      var STORAGE_KEY = ${storageKeyJson};
      var TOTAL = ${RECIPE_STAGE_COUNT};
      var saved = {};
      try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}") || {}; } catch (e) { saved = {}; }
      function updateProgress() {
        var doneCount = 0;
        var checks = document.querySelectorAll(".stage-check");
        for (var i = 0; i < checks.length; i++) {
          var cb = checks[i];
          var card = cb.closest(".card");
          if (cb.checked) { doneCount++; if (card) card.classList.add("is-done"); }
          else if (card) { card.classList.remove("is-done"); }
        }
        var label = document.getElementById("progress-label");
        var fill = document.getElementById("progress-fill");
        if (label) label.textContent = doneCount + " / " + TOTAL + " done";
        if (fill) fill.style.width = Math.round((doneCount / TOTAL) * 100) + "%";
      }
      var checks = document.querySelectorAll(".stage-check");
      for (var i = 0; i < checks.length; i++) {
        var cb = checks[i];
        cb.checked = Boolean(saved[String(cb.getAttribute("data-stage"))]);
        cb.addEventListener("change", function (ev) {
          var target = ev.currentTarget;
          saved[String(target.getAttribute("data-stage"))] = target.checked;
          try { localStorage.setItem(STORAGE_KEY, JSON.stringify(saved)); } catch (e) {}
          updateProgress();
        });
      }
      updateProgress();
      function fallbackCopy(text) {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand("copy"); } catch (e) {}
        document.body.removeChild(ta);
      }
      var buttons = document.querySelectorAll(".btn-copy");
      for (var j = 0; j < buttons.length; j++) {
        buttons[j].addEventListener("click", function (ev) {
          var btn = ev.currentTarget;
          var card = btn.closest(".card");
          var pre = card ? card.querySelector(".prompt-text") : null;
          var text = pre ? pre.textContent || "" : "";
          var finish = function () {
            btn.classList.add("copied");
            btn.textContent = "Copied!";
            setTimeout(function () { btn.classList.remove("copied"); btn.textContent = "Copy Prompt"; }, 1800);
          };
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(finish).catch(function () { fallbackCopy(text); finish(); });
          } else {
            fallbackCopy(text);
            finish();
          }
        });
      }
    })();
  </script>
</body>
</html>`;
}

