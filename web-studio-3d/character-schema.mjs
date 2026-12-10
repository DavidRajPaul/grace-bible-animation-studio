export const archetypes = [
  'adult_male',
  'adult_female',
  'child_boy',
  'child_girl',
  'elder_male',
  'elder_female',
];
export const slots = ['skin', 'hair', 'beard', 'eyes', 'top', 'bottom', 'belt', 'robe', 'footwear'];
export const clips = ['idle', 'walk', 'run', 'wave', 'sit', 'kneel', 'talk_gesture', 'bless'];
export const expressions = ['neutral', 'happy', 'sad', 'angry', 'surprised', 'aa', 'ee', 'ih', 'oh', 'ou'];
export const morphs = ['belly', 'shoulderWidth', 'chestBuild', 'hipWidth', 'jawWidth', 'age'];
export const bodyMorphs = morphs.slice(0, 4);

export const defaults = () => ({
  version: 1,
  archetype: 'adult_male',
  body: {
    heightScale: 1,
    belly: 0,
    shoulderWidth: 0,
    chestBuild: 0,
    hipWidth: 0,
    jawWidth: 0,
    age: 0,
  },
  hair: 'long',
  beard: 'full',
  wardrobe: {
    top: 'tunic',
    bottom: 'trousers',
    robe: 'mantle',
    footwear: 'sandals',
    hat: 'none',
  },
  colors: {
    skin: '#c58e67',
    hair: '#3b251b',
    beard: '#3b251b',
    eyes: '#422b1e',
    top: '#efe4cf',
    bottom: '#7a6552',
    belt: '#74452b',
    robe: '#9c3d32',
    footwear: '#5e3c29',
  },
  animation: 'idle',
  expression: 'neutral',
  wind: { windStrength: 0.4, windDirectionDeg: 45, gustFrequency: 0.6, turbulence: 0.3 },
  outline: 0.004,
  assets: {},
});

export const presets = {
  jesus: {
    label: 'Jesus (Biblical Showcase)',
    ...defaults(),
  },
  ari: {
    label: 'Ari (Adult Male)',
    ...defaults(),
    archetype: 'adult_male',
    hair: 'short',
    beard: 'short',
    wardrobe: { top: 'tunic', bottom: 'trousers', robe: 'none', footwear: 'sandals', hat: 'none' },
    colors: {
      skin: '#c9946d',
      hair: '#3a261d',
      beard: '#3a261d',
      eyes: '#3f2a1d',
      top: '#4f8c94',
      bottom: '#8a7a6a',
      belt: '#7d4d2c',
      robe: '#9c3d32',
      footwear: '#664028',
    },
  },
  miriam: {
    label: 'Miriam (Adult Female)',
    ...defaults(),
    archetype: 'adult_female',
    hair: 'braids',
    beard: 'none',
    wardrobe: { top: 'tunic', bottom: 'trousers', robe: 'none', footwear: 'sandals', hat: 'veil' },
    colors: {
      skin: '#cf9b74',
      hair: '#2f1e18',
      beard: '#2f1e18',
      eyes: '#473021',
      top: '#d6a46c',
      bottom: '#8c6d56',
      belt: '#7c3f34',
      robe: '#496e84',
      footwear: '#63402b',
    },
  },
  simeon: {
    label: 'Simeon (Elder Male)',
    ...defaults(),
    archetype: 'elder_male',
    body: { heightScale: 0.98, belly: 0.25, shoulderWidth: 0, chestBuild: 0.1, hipWidth: 0.1, jawWidth: 0.15, age: 0.85 },
    hair: 'short',
    beard: 'full',
    wardrobe: { top: 'tunic', bottom: 'trousers', robe: 'robe', footwear: 'sandals', hat: 'headband' },
    colors: {
      skin: '#bf8b69',
      hair: '#c8c4bc',
      beard: '#c8c4bc',
      eyes: '#45352b',
      top: '#dfd5c3',
      bottom: '#6f5c4d',
      belt: '#694732',
      robe: '#5d5369',
      footwear: '#543827',
    },
  },
  samuel: {
    label: 'Samuel (Child Boy)',
    ...defaults(),
    archetype: 'child_boy',
    hair: 'short',
    beard: 'none',
    wardrobe: { top: 'tunic', bottom: 'trousers', robe: 'none', footwear: 'sandals', hat: 'none' },
    colors: {
      skin: '#ce9972',
      hair: '#3e271c',
      beard: '#3e271c',
      eyes: '#422c1d',
      top: '#789668',
      bottom: '#8a735c',
      belt: '#74482a',
      robe: '#9c3d32',
      footwear: '#61412b',
    },
  },
  naomi: {
    label: 'Naomi (Child Girl)',
    ...defaults(),
    archetype: 'child_girl',
    hair: 'braids',
    beard: 'none',
    wardrobe: { top: 'tunic', bottom: 'trousers', robe: 'none', footwear: 'sandals', hat: 'headband' },
    colors: {
      skin: '#d4a17b',
      hair: '#382319',
      beard: '#382319',
      eyes: '#483021',
      top: '#c97b63',
      bottom: '#947862',
      belt: '#a66b3a',
      robe: '#5e7e8c',
      footwear: '#66432d',
    },
  },
};

const clamp = (x, min, max, f) => (Number.isFinite(x) ? Math.max(min, Math.min(max, x)) : f);
const one = (x, choices, f) => (choices.includes(x) ? x : f);

export function normalize(input = {}) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) {
    throw Error('Expected character object');
  }
  if (input.version !== undefined && input.version !== 1) {
    throw Error('Unsupported character schema version');
  }
  const d = defaults();
  d.archetype = one(input.archetype, archetypes, d.archetype);
  for (const k of Object.keys(d.body)) {
    d.body[k] = clamp(input.body?.[k], k === 'heightScale' ? 0.65 : 0, k === 'heightScale' ? 1.35 : 1, d.body[k]);
  }
  for (const k of slots) {
    if (/^#[0-9a-f]{6}$/i.test(input.colors?.[k])) d.colors[k] = input.colors[k];
  }
  d.hair = one(input.hair, ['none', 'short', 'long', 'braids', 'updo'], d.hair);
  d.beard = one(input.beard, ['none', 'short', 'full'], d.beard);
  for (const [k, opts] of Object.entries({
    top: ['none', 'tunic'],
    bottom: ['none', 'trousers'],
    robe: ['none', 'robe', 'mantle'],
    footwear: ['none', 'sandals'],
    hat: ['none', 'headband', 'veil'],
  })) {
    d.wardrobe[k] = one(input.wardrobe?.[k], opts, d.wardrobe[k]);
  }
  d.animation = one(input.animation, clips, d.animation);
  d.expression = one(input.expression, expressions, d.expression);
  for (const k of Object.keys(d.wind)) {
    d.wind[k] = clamp(
      input.wind?.[k],
      0,
      k === 'windDirectionDeg' ? 360 : k === 'gustFrequency' ? 3 : k === 'windStrength' ? 2 : 1,
      d.wind[k]
    );
  }
  d.outline = clamp(input.outline, 0, 0.012, d.outline);
  for (const k of ['base', 'top', 'bottom', 'robe', 'footwear', 'hat', 'hair', 'beard', 'animation']) {
    if (typeof input.assets?.[k] === 'string' && input.assets[k].length < 512) {
      d.assets[k] = input.assets[k];
    }
  }
  return d;
}

export const serialize = (s) => JSON.stringify(normalize(s), null, 2);
