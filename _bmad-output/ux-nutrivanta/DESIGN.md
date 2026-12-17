---
name: NutriVanta
description: Warm, calm, editorial design system for everyday Indian meal planning.
status: final
updated: "2026-12-14"
colors:
  background: '#FBF7F0'
  surface: '#FFFFFF'
  surface-sunken: '#F3EDE2'
  ink: '#1F2421'
  ink-muted: '#55605A'
  outline: '#7D877F'
  hairline: '#E6DED0'
  primary: '#1F5C45'
  on-primary: '#FFFFFF'
  accent: '#E0A019'
  on-accent: '#1F2421'
  focus: '#0B63CE'
  success-ink: '#1B523D'
  success-bg: '#E3F1E8'
  caution-ink: '#6B4700'
  caution-bg: '#FFF1CC'
  block-ink: '#8C2F1B'
  block-bg: '#FBE9E4'
  refer-ink: '#5A2A55'
  refer-bg: '#F5EAF3'
typography:
  display: { fontFamily: 'Fraunces, Georgia, serif', fontSize: '2.5rem', fontWeight: 600, lineHeight: 1.15 }
  title: { fontFamily: 'Fraunces, Georgia, serif', fontSize: '1.5rem', fontWeight: 600, lineHeight: 1.25 }
  heading: { fontFamily: 'Inter, system-ui, sans-serif', fontSize: '1.125rem', fontWeight: 600, lineHeight: 1.4 }
  body: { fontFamily: 'Inter, system-ui, sans-serif', fontSize: '1rem', fontWeight: 400, lineHeight: 1.6 }
  label: { fontFamily: 'Inter, system-ui, sans-serif', fontSize: '0.875rem', fontWeight: 500, lineHeight: 1.4 }
  numeric: { fontFamily: 'Inter, system-ui, sans-serif', fontSize: '1rem', fontWeight: 500, lineHeight: 1.4 }
rounded: { sm: '8px', md: '14px', lg: '22px', full: '9999px' }
shadows: { raised: '0 2px 12px rgba(74, 56, 24, 0.10)', floating: '0 12px 32px rgba(74, 56, 24, 0.18)' }
motion: { quick: '120ms', base: '200ms', card: '240ms', swap: '280ms', ease: 'cubic-bezier(0.2, 0, 0, 1)' }
image-ratio: { hero: '4 / 3', card: '1 / 1', detail: '3 / 2' }
focus-ring: { width: '2px', offset: '2px', color: '{colors.focus}' }
spacing: { '1': '4px', '2': '8px', '3': '12px', '4': '16px', '6': '24px', '8': '32px', '12': '48px', gutter: '24px', margin-mobile: '16px' }
components:
  button-primary: { background: '{colors.primary}', color: '{colors.on-primary}', radius: '{rounded.full}', minHeight: '48px' }
  button-secondary: { background: '{colors.surface}', color: '{colors.primary}', border: '{colors.outline}', radius: '{rounded.full}', minHeight: '48px' }
  chip: { background: '{colors.surface}', border: '{colors.outline}', radius: '{rounded.full}', minHeight: '44px' }
  chip-selected: { background: '{colors.primary}', color: '{colors.on-primary}' }
  meal-card: { background: '{colors.surface}', border: '{colors.hairline}', radius: '{rounded.lg}', padding: '{spacing.4}' }
  reason-tag: { background: '{colors.surface-sunken}', color: '{colors.ink}', radius: '{rounded.sm}' }
  banner-demo: { background: '{colors.surface-sunken}', color: '{colors.ink}' }
  button-disabled: { background: '{colors.surface-sunken}', color: '{colors.ink-muted}' }
  panel-ask: { background: '{colors.caution-bg}', color: '{colors.caution-ink}', radius: '{rounded.md}' }
  panel-block: { background: '{colors.block-bg}', color: '{colors.block-ink}', radius: '{rounded.md}' }
  panel-refer: { background: '{colors.refer-bg}', color: '{colors.refer-ink}', radius: '{rounded.md}' }
---

## Brand & Style

A well-kept Indian kitchen notebook, not a clinic or a fitness tracker. Warm paper background, deep leaf green, a little turmeric, generous space, food shown large. Confident and plain-spoken. [ASSUMPTION: direction chosen by the designer; the founder has not confirmed it.]

## Colors

- `{colors.primary}`: actions and selection.
- `{colors.accent}`: small highlights and illustration. Never text on `{colors.background}`.
- `{colors.hairline}` is decorative. Control borders use `{colors.outline}` (at least 3:1).
- Outcome colours are paired with an icon and a heading. Colour never carries meaning alone.
- Refer uses a calm plum, not alarm red: it is a boundary, not an error.

Checked contrast: ink on background 14.8:1; muted ink 6.1:1; white on primary 7.9:1; outcome text on its panel 7.1:1 or higher. Light theme only in release 1.

## Typography

The display size scales with `clamp(1.75rem, 6vw, 2.5rem)`. Fraunces for welcome and dish titles; Inter for everything read or tapped. Both are open-licence fonts, self-hosted. Body never below `{typography.body.fontSize}`. Numbers use tabular figures. Devanagari and other scripts arrive with translation (Noto family).

## Layout & Spacing

4px base. Mobile first: one column, `{spacing.margin-mobile}` margins. From 768px: two columns. From 1200px: 12-column grid, content capped at 1120px, `{spacing.gutter}` gutters. Spacing between sections `{spacing.12}`, within cards `{spacing.4}`.

## Elevation & Depth

Three levels: flat (page), raised (card: soft warm shadow), floating (sheet and dialog). Depth separates layers; it does not decorate. One subtle warm gradient is allowed behind the welcome hero.

## Shapes

Cards `{rounded.lg}`, panels `{rounded.md}`, buttons and chips `{rounded.full}`.

## Components

| Component | Anatomy | States |
|---|---|---|
| `meal-card` | slot label, image, dish name, time, up to two reason tags, "Swap" | rest, hover lift, focus ring, loading, void |
| `chip` | icon, label | off, selected (with tick), disabled |
| `reason-tag` | short true reason | static |
| `outcome panel` | icon, heading, reason, next action | ask, block, refer, no plan |
| `value row` | name, value, unit, source mark | value, "not available" |
| `banner-demo` | fixed text | always visible |

Icons: Lucide, 1.75px stroke, 20 or 24px, always with a label except close and back.

## Food imagery and 3D

- Two heroes: a pre-rendered 3D thali on Welcome, and the four-bowl thali on Today. Served as an image, with no 3D engine in release 1.
- Dish images only if owned or licensed, and only if they show that dish. Otherwise commission a distinct illustration or render per dish; a shared placeholder is only the failure fallback. A wrong photo is a false claim.
- Every image has a recorded source and licence.

## Do's and Don'ts

| Do | Don't |
|---|---|
| Show food and reasons first | Show calorie rings, scores, streaks or meters that imply a target |
| Say "not available" | Show 0 for a missing value |
| Label demo and data source | Hide limits in a footer |
| Use motion to explain change | Animate for decoration or block input |

## Amendment 2026-12-16: redesign (supersedes the values above where they differ)

Requested by the founder: premium wellness look, soft sage and warm ivory, real photography, smoother motion.
The tokens of record are the CSS custom properties in `app/frontend/src/styles.css`.

| Area | Now |
|---|---|
| Colour | ivory `#F6F3EA`, surface `#FFFDF9`, sage `#E3E9DD` / `#52725C`, forest primary `#274A3B`, terracotta `#A2553A` (eyebrows), muted gold `#C7A25A` (decoration only) |
| Macro bar | protein `#1F8A5F`, carbohydrate `#C07F2C`, fat `#9A4F93`; always with gaps and a labelled legend |
| Type | Fraunces 500 for headings, Inter for everything read or tapped |
| Shape and depth | radius 10 / 16 / 24 / full; two soft green-grey shadows |
| Navigation | Home, Ask, Recipes, Meal plan, Profile (top from 860px, bottom bar below). Sources is in the footer |
| Imagery | Only licensed photos shown on the recipe's own source page, with credit. The cartoon illustrations are removed; dishes with no photo say so |
| Motion | page rise, sliding navigation marker, card stagger and hover, scroll reveal on Home, pointer tilt on the Home photos. All off under reduced motion |

Still in force: no calorie rings, scores, streaks or target meters. The macro bar shows composition of an estimate, not progress.
