/* The brand mark, and a plain initial for the three prototype dishes, which have no photograph.
   Recipe imagery elsewhere is always a licensed photo from the recipe's own source page. */

export const Mark = () => (
  <svg viewBox="0 0 32 32" width="30" height="30" aria-hidden="true" focusable="false">
    <rect width="32" height="32" rx="9" fill="#274A3B" />
    <path d="M24 8c-10 0-15 5-15 10 0 2 .6 3.800 1.800 5C12 17 16 13 21.500 11.500c-5 3-7.700 7-8.400 12.600C20 25 24 19 24 8Z" fill="#E3E9DD" />
    <circle cx="23" cy="23.500" r="2.200" fill="#C7A25A" />
  </svg>
)

export const Initial = ({ name }: { name: string }) => <div className="no-photo" aria-hidden="true">{name[0]}</div>
