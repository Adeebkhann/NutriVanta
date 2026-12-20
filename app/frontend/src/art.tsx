/* The brand mark, and a plain initial for the three prototype dishes, which have no photograph.
   Recipe imagery elsewhere is always a licensed photo from the recipe's own source page. */

export const Mark = () => (
  <svg viewBox="0 0 32 32" width="30" height="30" aria-hidden="true" focusable="false">
    <rect width="32" height="32" rx="9" fill="#15803D" />
    <path d="M24 8c-10 0-15 5-15 10 0 2 .6 3.800 1.800 5C12 17 16 13 21.500 11.500c-5 3-7.700 7-8.400 12.600C20 25 24 19 24 8Z" fill="#EADFCE" />
    <circle cx="23" cy="23.500" r="2.200" fill="#E58A1F" />
  </svg>
)

export const Initial = ({ name }: { name: string }) => <div className="no-photo" aria-hidden="true">{name[0]}</div>

/* The NutriVanta wordmark: letters settle in one by one, then a slow wave passes through now and then. */
export const Wordmark = ({ className = '' }: { className?: string }) => (
  <span className={`wordmark ${className}`} role="text" aria-label="NutriVanta">
    {[...'NutriVanta'].map((c, i) => <span key={i} aria-hidden className={i >= 5 ? 'wm-b' : 'wm-a'} style={{ ['--i' as string]: i }}>{c}</span>)}
  </span>
)

/* A pan on a flame: pieces of food toss and steam rises. Used wherever the app is loading. */
export const Cooking = ({ size = 150 }: { size?: number }) => (
  <svg className="cooking" viewBox="0 0 240 170" width={size} height={size * 170 / 240} aria-hidden="true" focusable="false">
    <g className="flame"><path d="M92 160c-8-8-6-16 0-23 1 6 5 8 8 6-1-5 1-9 5-13 3 9 11 14 8 24-3 5-14 8-21 6z" fill="#F59E0B" /><path d="M104 160c-4-4-3-8 0-12 1 3 3 4 5 3 0 3 3 5 1 9-1 2-4 2-6 0z" fill="#FDE68A" /></g>
    <g className="flame f2"><path d="M130 160c-6-6-4-12 0-17 1 4 4 6 6 4 0 4 4 7 2 13-2 3-6 3-8 0z" fill="#F59E0B" /></g>
    <g className="steam" fill="none" stroke="#9CA3AF" strokeWidth="3" strokeLinecap="round">
      <path className="s1" d="M80 54c-6-8 6-12 0-22" /><path className="s2" d="M112 50c-6-8 6-12 0-22" /><path className="s3" d="M144 54c-6-8 6-12 0-22" />
    </g>
    <g className="pan">
      <g className="bits">
        <rect className="b1" x="88" y="84" width="14" height="14" rx="3" fill="#F5EEDA" stroke="#D6C79B" />
        <circle className="b2" cx="116" cy="90" r="7" fill="#22C55E" />
        <path className="b3" d="M138 98l-6-14 12 2z" fill="#F97316" />
        <circle className="b4" cx="104" cy="92" r="6" fill="#EF4444" />
        <circle className="b5" cx="130" cy="90" r="4.500" fill="#22C55E" />
      </g>
      <path d="M62 96h108c0 22-14 38-54 38S62 118 62 96z" fill="#262626" />
      <path d="M62 96h108" stroke="#525252" strokeWidth="5" strokeLinecap="round" />
      <path d="M170 100l54-10c5-1 8 4 3 7l-54 14z" fill="#404040" />
      <path d="M70 100c8 14 22 22 46 22" stroke="#4B4B4B" strokeWidth="3" fill="none" strokeLinecap="round" />
    </g>
  </svg>
)
