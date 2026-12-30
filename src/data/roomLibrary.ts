export interface RoomColorPalette {
  name: string;
  colors: string;
  lighting: string;
}

export interface RoomLibraryItem {
  id: string;
  label: string;
  roomType: string;
  imageUrl: string;
  description: string;
  issuesToFix: string;
  colorPalettes: RoomColorPalette[];
}

export const ROOM_LIBRARY: RoomLibraryItem[] = [
  {
    id: 'yellow-sectional-lounge',
    label: 'Yellow Sectional',
    roomType: 'Yellow Sectional Living Room',
    imageUrl: '/assets/aistudio/images__3__b2e392c2.jpeg',
    description:
      'Living room with a bright mustard-yellow sectional sofa and white pillows, heavy dark patterned curtain, dark patterned rug, black panelled door, low TV stand, standing fan, fluted white column, and blue LED tray ceiling.',
    issuesToFix:
      'remove the standing fan and cluttered dark patterned rug, soften the harsh blue ceiling LEDs to warm white, replace heavy dark curtains with breathable coordinated drapes, and harmonize the loud yellow sofa with grounded tones',
    colorPalettes: [
      {
        name: 'Warm Terracotta & Linen',
        colors: 'warm sand walls, cream linen curtains, charcoal-trimmed oak TV unit, terracotta and cream cushions',
        lighting: 'warm white recessed and floor lamp lighting replacing the blue LEDs',
      },
      {
        name: 'Sage Green & Walnut',
        colors: 'soft off-white walls, sage-green drapes, walnut media console, woven cream rug, sage and mustard-tied pillows',
        lighting: 'soft warm cove lighting with a brass arched floor lamp',
      },
      {
        name: 'Modern Charcoal & Cream',
        colors: 'matte alabaster walls, warm taupe curtains, matte-black framed art, textured ivory rug, muted rust and charcoal cushions',
        lighting: 'balanced warm 3000K tray ceiling lighting and a sleek corner lamp',
      },
    ],
  },
  {
    id: 'grey-beige-tray-lounge',
    label: 'Grey & Beige Lounge',
    roomType: 'Modern Grey & Beige Living Room',
    imageUrl: '/assets/aistudio/images__4__02c6f0e0.jpeg',
    description:
      'Spacious tiled living room with a dark grey tufted sofa, beige sofa, grey accent armchair, small round white coffee table on a grey rug, beige curtains, narrow wood-slat window, large blank back wall, and blue LED tray ceiling.',
    issuesToFix:
      'fix the harsh blue LED tray ceiling to warm ambient light, fill the stark empty back wall, balance the mismatched grey and beige seating with cohesive pillows and a larger grounded rug, and add layered height near the blank corner',
    colorPalettes: [
      {
        name: 'Champagne Gold & Charcoal',
        colors: 'warm ivory plaster walls, champagne-gold art frames, textured oatmeal rug, cognac and charcoal cushions',
        lighting: 'warm 2700K ceiling cove strip replacing the blue LEDs plus a sculptural floor lamp',
      },
      {
        name: 'Eucalyptus & Warm Oak',
        colors: 'soft greige walls, natural oak wall slats, muted eucalyptus cushions, lush tall indoor tree, woven neutral rug',
        lighting: 'warm diffused pendant glow and matching soft cove lighting',
      },
      {
        name: 'Coastal Slate & Sand',
        colors: 'crisp warm white walls, dusty slate-blue and sand throw pillows, large abstract coastal canvas, cream bouclé ottoman',
        lighting: 'soft warm daylight balance with warm tray lighting',
      },
    ],
  },
  {
    id: 'dark-sofa-tv-lounge',
    label: 'Dark Sofa TV Room',
    roomType: 'Dark Sofa TV Lounge',
    imageUrl: '/assets/aistudio/images__2__7864e4a9.jpeg',
    description:
      'Compact living room with a dark navy-black sofa, clashing lime-green and red pillows, cluttered wooden coffee table, wall-mounted TV with dangling cord, round wall clock, tripod floor lamp, two dark doors, and light tiled floor.',
    issuesToFix:
      'clear the remotes and clutter off the coffee table, remove clashing red and lime pillows, hide the dangling TV cord, replace the small wall clock with balanced TV wall styling, and tie the dark sofa to the warm wood table',
    colorPalettes: [
      {
        name: 'Walnut Slat & Cream',
        colors: 'vertical walnut slats framing the TV, warm cream and caramel cushions, matte ceramic coffee tray, soft ivory rug',
        lighting: 'warm hidden LED strip behind the TV panel and warm tripod lamp glow',
      },
      {
        name: 'Olive & Brushed Brass',
        colors: 'olive-green accent pillows, cream knit throw, brass-accented coffee table styling, large framed art above sofa',
        lighting: 'soft warm amber reading glow from the tripod floor lamp',
      },
      {
        name: 'Minimalist Stone & Taupe',
        colors: 'textured warm grey TV backdrop, taupe linen cushions, sculptural white vase, neat low-profile woven rug',
        lighting: 'clean neutral-warm indirect lighting eliminating harsh wall shadows',
      },
    ],
  },
  {
    id: 'ombre-curtain-bedroom',
    label: 'Ombre Bedroom',
    roomType: 'Master Bedroom Makeover',
    imageUrl:
      '/assets/aistudio/0699eefe888a0f-modern-3-bedroom-with-facilities-on-550sqm-land-detached-bungalows-for-sale-ologuneru-ibadan-oyo_e88d063b.jpg',
    description:
      'White-tiled bedroom with a black upholstered bed, rumpled white sheet, small bright pink bathmat rug, pink-and-grey ombre curtains, standing pedestal fan, wall AC unit, small nightstand, and dark wardrobe.',
    issuesToFix:
      'remove the standing fan and tiny mismatched pink mat, tidy and layer the bed linens, replace the loud pink ombre curtains with cohesive full-length drapes, and ground the glossy white tile floor with a properly sized area rug',
    colorPalettes: [
      {
        name: 'Dusty Rose & Charcoal',
        colors: 'crisp white hotel duvet, charcoal runner and layered pillows, muted dusty-rose linen curtains, large cream area rug',
        lighting: 'warm bedside table lamp glow paired with soft ceiling downlights',
      },
      {
        name: 'Warm Taupe & Ivory',
        colors: 'ivory waffle duvet, layered warm taupe cushions, full-length beige linen drapes, textured cream rug, walnut framed art',
        lighting: 'soft golden bedside sconces and warm recessed ceiling light',
      },
      {
        name: 'Sage Retreat & Oak',
        colors: 'crisp white bedding, muted sage throw blanket and pillows, soft cream sheer and sage blackout drapes, natural woven rug',
        lighting: 'airy balanced daylight with warm bedside accent lamp',
      },
    ],
  },
  {
    id: 'caramel-charcoal-lounge',
    label: 'Caramel & Charcoal',
    roomType: 'Caramel & Charcoal Living Room',
    imageUrl:
      '/assets/aistudio/0650e8326a6cbd-fully-furnished-luxury-one-1-bedroom-apartment-ensuite-mini-flats-short-let-kubwa-abuja_508f509c.jpg',
    description:
      'Living room with tufted caramel armchair and sofa, dark grey tufted sofa, black-and-white zebra roller blind, walnut-and-white TV wall unit, black coffee table, dark floral rug, bare white side walls, and wall AC.',
    issuesToFix:
      'remove the busy black floral rug and harsh zebra blind glare, replace the boxy black coffee table with a lighter harmonized piece, add art and greenery to bare white walls, and bridge the caramel and grey sofas cleanly',
    colorPalettes: [
      {
        name: 'Espresso, Cream & Caramel',
        colors: 'large cream geometric rug, walnut coffee table with ceramic tray, cream and caramel cushions unifying both sofas, soft beige drapes',
        lighting: 'warm floor lamp beside the caramel chair and balanced soft ceiling light',
      },
      {
        name: 'Warm Terracotta & Walnut',
        colors: 'linen curtains replacing zebra blinds, terracotta and ivory throw pillows, framed abstract earth-tone art, tall olive tree',
        lighting: 'soft golden afternoon light filtering through sheer linen curtains',
      },
      {
        name: 'Modern Greige & Brass',
        colors: 'muted greige plush rug, round travertine-and-brass coffee table, crisp ivory and charcoal pillows, minimalist brass wall sconce',
        lighting: 'warm boutique-hotel ambient lighting across the seating zone',
      },
    ],
  },
  {
    id: 'luxury-grey-gold-lounge',
    label: 'Grey & Gold Lounge',
    roomType: 'Modern Luxury Living Room',
    imageUrl: '/assets/aistudio/838440688_e6243027.jpg',
    description:
      'Bright tiled living room with a light grey sectional, dark charcoal armchairs with rust cushions, modern circular chandelier, warm gold cove plus blue ceiling spotlights, bold zebra rug, taupe-and-white curtains, and sleek TV console.',
    issuesToFix:
      'replace the clashing cool blue spotlights so lighting matches the warm gold cove, swap the distracting zebra rug for a calmer refined pattern, style the empty wall between the TV and curtains, and add cohesive height and coffee table decor',
    colorPalettes: [
      {
        name: 'Warm Taupe & Brushed Gold',
        colors: 'soft cream abstract rug, warm taupe and rust velvet pillows, large framed gold-accented wall art, travertine coffee tray with vase',
        lighting: 'uniform warm white spotlights harmonized with the golden cove and chandelier',
      },
      {
        name: 'Deep Emerald & Cream',
        colors: 'plush ivory wool rug, deep emerald and soft cream accent pillows, tall fiddle-leaf fig by the curtains, sculptural brass bowl',
        lighting: 'cohesive warm 3000K recessed lighting replacing blue tint',
      },
      {
        name: 'Architectural Walnut & Ivory',
        colors: 'minimalist ribbed walnut wall accent, warm ivory textured rug, muted cognac leather pouf and pillows, sleek ceramic styling',
        lighting: 'layered warm ambient lighting matching the circular pendant chandelier',
      },
    ],
  },
  {
    id: 'compact-beige-bedroom',
    label: 'Compact Beige Room',
    roomType: 'Compact Beige Bedroom',
    imageUrl: '/assets/aistudio/images__1__f13d5d95.jpeg',
    description:
      'Small tiled bedroom with a diamond-tufted beige bed, bold dark patterned sheet, bulky beige armchair squeezed right against the bed, dark standing fan, pink bag on top of a floral-decal wardrobe, tiny doormat rug, and mismatched curtains.',
    issuesToFix:
      'remove the clutter bag on the wardrobe, standing fan, and oversized chair blocking the bed; replace the busy patterned bedding and mismatched curtains; ground the floor with a proper rug; and add soft warm styling',
    colorPalettes: [
      {
        name: 'Cream Linen & Honey Oak',
        colors: 'crisp ivory linen bedding, warm oatmeal throw, matching full-length cream curtains, small oak nightstand with lamp, cream braided rug',
        lighting: 'warm bedside table lamp adding cozy depth to both windows',
      },
      {
        name: 'Muted Sage & Warm Sand',
        colors: 'clean sand duvet with muted sage pillows, plain sage-beige curtains, sleek wall art beside window, soft neutral area rug',
        lighting: 'soft warm natural light balanced with a compact sconce',
      },
      {
        name: 'Blush Taupe & Ivory',
        colors: 'white textured quilt, dusty-taupe and blush accent pillows, cohesive sheer ivory drapes, small woven pouf and ceramic vase',
        lighting: 'gentle warm golden bedside glow',
      },
    ],
  },
  {
    id: 'navy-neon-lounge',
    label: 'Navy Velvet Lounge',
    roomType: 'Navy Velvet Apartment Lounge',
    imageUrl:
      '/assets/aistudio/068d3de4da9d9d-luxury-1-bedroom-apartment-in-a-serene-environment-mini-flats-short-let-mowe-ofada-ogun_32152261.jpeg',
    description:
      'Lounge with a navy velvet sofa, clashing hot-pink and orange velvet pillows, striped wood coffee table with remotes and figurine, dangling TV cords, dartboard, tall dried-grass vase, Afrocentric wall art, and loud red/blue neon ceiling strips.',
    issuesToFix:
      'calm the clashing red and blue neon ceiling strips to warm ambient white, remove the hot-pink pillows, dog figurine, remotes, and dangling TV cords, replace the dartboard with refined decor matching the art, and harmonize the navy sofa palette',
    colorPalettes: [
      {
        name: 'Navy, Ochre & Warm Wood',
        colors: 'muted ochre and cream cushions replacing hot pink, clean walnut-styled coffee table tray, hidden TV cables, framed warm gold accent replacing dartboard',
        lighting: 'soft warm-white recessed cove glow replacing harsh red and blue neon',
      },
      {
        name: 'Midnight Blue & Cream Bouclé',
        colors: 'textured ivory and slate-blue pillows, clean white ceramic vase with pampas grass, crisp cable-free TV wall, plush cream area rug',
        lighting: 'cohesive soft warm gallery lighting across the artwork and sofa',
      },
      {
        name: 'Emerald, Navy & Brass',
        colors: 'deep forest-green and camel cushions, brass coffee table accents, tidy woven basket storage, minimalist vertical wall sconce',
        lighting: 'calm warm amber indirect ceiling strip',
      },
    ],
  },
  {
    id: 'brown-curtain-bedroom',
    label: 'Cozy Bedroom',
    roomType: 'Cozy Bedroom Refresh',
    imageUrl: '/assets/aistudio/images_a685c083.jpeg',
    description:
      'Bedroom with a grey upholstered headboard bed covered in rumpled sheets and loose clothes, clothes piled at the foot of the bed, dark brown curtains, small busy framed print, dark shaggy doormat rug, and a glowing bedside lamp.',
    issuesToFix:
      'remove all loose clothes and messy bedding from the bed and floor, straighten and layer fresh hotel-style linens, replace the tiny mismatched wall print and small rug, and soften the heavy brown curtains to match the headboard',
    colorPalettes: [
      {
        name: 'Crisp White & Warm Caramel',
        colors: 'fluffy white duvet with folded caramel throw, layered crisp white and taupe pillows, warm oatmeal drapes, large soft beige rug',
        lighting: 'warm inviting bedside lamp balanced with soft daylight',
      },
      {
        name: 'Slate Grey & Soft Linen',
        colors: 'white and light grey layered bedding, woven slate throw, full-length stone-linen curtains, minimalist wide canvas art, plush ivory rug',
        lighting: 'soft warm evening bedside glow',
      },
      {
        name: 'Olive & Natural Wood',
        colors: 'clean ivory quilt, olive-green linen cushions and runner, warm beige sheer-layered curtains, wood-framed botanical print',
        lighting: 'warm diffused nightstand lighting',
      },
    ],
  },
  {
    id: 'gold-wallpaper-bedroom',
    label: 'Gold Wallpaper Room',
    roomType: 'Statement Wallpaper Bedroom',
    imageUrl:
      '/assets/aistudio/single-room-with-kitchen-lekki-ikate-comex27s-with-24-hours-electricity-and-security-8Rp9KJDS7nb8tdbNE7hB_b23fb787.jpg',
    description:
      'Compact bedroom with bold gold-and-brown Greek-key wallpaper, loud yellow heart-patterned bedding, shiny silver-and-black patterned curtains, dark wood wardrobe, tiny nightstand, and grey wood-look tile floor.',
    issuesToFix:
      'tone down the competing patterns by replacing the heart-patterned yellow bedding and shiny metallic curtains with calm solid textures, harmonize the bold wall with solid rich neutrals, and add a grounded bedside rug and warm lamp',
    colorPalettes: [
      {
        name: 'Espresso & Warm Ivory',
        colors: 'calm solid ivory hotel bedding, rich espresso throw runner, matte cream linen curtains replacing shiny metallic drapes, warm woven bedside rug',
        lighting: 'soft warm brass wall sconce replacing harsh glare',
      },
      {
        name: 'Champagne & Charcoal',
        colors: 'charcoal and crisp white layered duvet, soft matte champagne drapes, minimalist black-and-white framed art, plush neutral rug',
        lighting: 'diffused warm bedside lamp balancing the bold wallpaper',
      },
      {
        name: 'Cream & Forest Accent',
        colors: 'clean white duvet, muted deep-green pillows and throw, matte taupe blackout curtains, small ceramic bedside lamp and plant',
        lighting: 'warm inviting 2700K glow harmonizing the gold tones',
      },
    ],
  },
];

const ROTATION_STORAGE_KEY = 'framestage_room_rotation_v1';

interface RotationState {
  remainingIds: string[];
  lastRoomId: string | null;
  usedPalettes: Record<string, string[]>;
}

function readRotationState(): RotationState {
  try {
    const raw = localStorage.getItem(ROTATION_STORAGE_KEY);
    if (!raw) return { remainingIds: [], lastRoomId: null, usedPalettes: {} };
    const parsed = JSON.parse(raw) as Partial<RotationState>;
    return {
      remainingIds: Array.isArray(parsed.remainingIds) ? parsed.remainingIds : [],
      lastRoomId: typeof parsed.lastRoomId === 'string' ? parsed.lastRoomId : null,
      usedPalettes: parsed.usedPalettes && typeof parsed.usedPalettes === 'object' ? parsed.usedPalettes : {},
    };
  } catch {
    return { remainingIds: [], lastRoomId: null, usedPalettes: {} };
  }
}

export function pickNextRoomAndPalette(preferredId?: string | null): {
  room: RoomLibraryItem;
  palette: RoomColorPalette;
} {
  const byId = new Map(ROOM_LIBRARY.map((r) => [r.id, r]));
  const state = readRotationState();
  let remaining = state.remainingIds.filter((id) => byId.has(id));
  let chosenId: string;

  if (preferredId && byId.has(preferredId)) {
    chosenId = preferredId;
    remaining = remaining.filter((id) => id !== chosenId);
  } else {
    if (remaining.length === 0) {
      remaining = ROOM_LIBRARY.map((r) => r.id);
      for (let i = remaining.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [remaining[i], remaining[j]] = [remaining[j], remaining[i]];
      }
      if (remaining.length > 1 && remaining[0] === state.lastRoomId) {
        const swap = 1 + Math.floor(Math.random() * (remaining.length - 1));
        [remaining[0], remaining[swap]] = [remaining[swap], remaining[0]];
      }
    }
    chosenId = remaining.shift()!;
  }

  const room = byId.get(chosenId)!;
  const used = state.usedPalettes[chosenId] ?? [];
  const unused = room.colorPalettes.filter((p) => !used.includes(p.name));
  let palette: RoomColorPalette;
  let nextUsed: string[];

  if (unused.length === 0) {
    const lastPalette = used[used.length - 1];
    const pool = room.colorPalettes.filter((p) => p.name !== lastPalette);
    palette = (pool.length ? pool : room.colorPalettes)[Math.floor(Math.random() * (pool.length || room.colorPalettes.length))];
    nextUsed = [palette.name];
  } else {
    palette = unused[Math.floor(Math.random() * unused.length)];
    nextUsed = [...used, palette.name];
  }

  const nextState: RotationState = {
    remainingIds: remaining,
    lastRoomId: chosenId,
    usedPalettes: { ...state.usedPalettes, [chosenId]: nextUsed },
  };
  try {
    localStorage.setItem(ROTATION_STORAGE_KEY, JSON.stringify(nextState));
  } catch {
    // Ignore storage quota errors
  }

  return { room, palette };
}
