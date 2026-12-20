import '@fontsource/inter/latin-400.css'
import '@fontsource/inter/latin-500.css'
import '@fontsource/inter/latin-600.css'
import '@fontsource/fraunces/latin-500.css'
import '@fontsource/fraunces/latin-600.css'
import '@fontsource/bodoni-moda/latin-400.css'
import '@fontsource/bodoni-moda/latin-500.css'
import '@fontsource/bodoni-moda/latin-400-italic.css'
import './styles.css'
import { CalendarDays, ChefHat, LayoutDashboard, LineChart, Info, LogOut, MessageSquareText, PanelLeftClose, PanelLeftOpen, Settings as SettingsIcon, UserRound } from 'lucide-react'
import { MotionConfig, motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { api, authApi, type Account, type Me, type Meal } from './api'
import { Mark, Wordmark } from './art'
import Assistant from './Assistant'
import About from './screens/About'
import Ask from './screens/Ask'
import Auth from './screens/Auth'
import Start from './screens/Start'
import Dashboard from './screens/Dashboard'
import Dietitian from './screens/Dietitian'
import Explore from './screens/Explore'
import Keto from './screens/Keto'
import Library, { DishDetail, EMPTY_QUERY } from './screens/Library'
import MyDietPlan from './screens/MyDietPlan'
import Profile from './screens/Profile'
import Progress from './screens/Progress'
import Recipe from './screens/Recipe'
import Settings from './screens/Settings'
import Sources from './screens/Sources'
import { Failure, Skeleton, useLoad } from './ui'

const PRIMARY_NAV = [
  { href: '#/', label: 'Dashboard', icon: LayoutDashboard },
  { href: '#/plan', label: 'My Diet Plan', icon: CalendarDays },
  { href: '#/progress', label: 'My Progress', icon: LineChart },
  { href: '#/profile', label: 'My Profile', icon: UserRound },
]
const SECONDARY_NAV = [
  { href: '#/explore', label: 'Recipes', icon: ChefHat },
  { href: '#/ask', label: 'Food & Nutrition', icon: MessageSquareText },
  { href: '#/about', label: 'About', icon: Info },
  { href: '#/settings', label: 'Settings', icon: SettingsIcon },
]
const TITLES: Record<string, string> = { '': 'Dashboard', dietitian: 'AI Dietitian', plan: 'My Diet Plan', progress: 'My Progress', profile: 'My Profile', explore: 'Recipes', ask: 'Food & Nutrition', settings: 'Settings', about: 'About', welcome: 'Start page', keto: 'Keto', sources: 'Sources' }

function Shell({ me, onSignOut }: { me: Me; onSignOut: () => void }) {
  const [route, setRoute] = useState(location.hash || '#/')
  // Held in memory only. The one thing kept is the profile a person chooses to save, on the server.
  const [excluded, setExcluded] = useState<string[]>([])
  const [featured, setFeatured] = useState<string | null>(null)
  const [query, setQuery] = useState(EMPTY_QUERY)
  const [selectedMeal, setSelectedMeal] = useState<Meal | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  // The saved profile comes from the server. Nothing that uses it is drawn until it has been read.
  const loaded = useLoad(api.profile, 'profile')
  const [changed, setChanged] = useState<Account | null>(null)
  const account = changed ?? loaded.data
  const [ready, setReady] = useState(false)
  // The recipe explorer opens on the saved food pattern; without a profile it stays vegetarian without egg.
  const browse = (p: Account['profile']) => setQuery(q => ({ ...q, page: 1, diet: !p ? '' : p.diet === 'vegan' ? 'vegan'
    : p.diet === 'vegetarian' ? (p.eggs ? 'eggs' : '') : p.eggs ? 'non-vegetarian' : '' }))
  useEffect(() => { if (loaded.data) { browse(loaded.data.profile) } }, [loaded.data])
  // A saved edit starts the day again under the new choices. Saving a favourite from a recipe leaves today alone.
  const onAccount = (next: Account, restart: boolean) => { setChanged(next); if (restart) { browse(next.profile) } }
  const refresh = () => { setChanged(null); loaded.retry() }
  const waiting = loaded.error
    ? <Failure message={`Your saved profile couldn't be read, so no meals were planned. ${loaded.error}`} retry={loaded.retry} />
    : <Skeleton label="Reading your profile" />
  // Where a recipe was opened from, so its back link returns there.
  const origin = useRef<'plan' | 'explore' | 'keto'>('explore')

  useEffect(() => {
    const change = (e: HashChangeEvent) => {
      const before = new URL(e.oldURL).hash.split('/')[1]
      if (before !== 'dish') origin.current = before === 'plan' ? 'plan' : before === 'keto' ? 'keto' : 'explore'
      setRoute(location.hash || '#/')
      window.scrollTo({ top: 0, behavior: 'instant' })
    }
    addEventListener('hashchange', change)
    return () => removeEventListener('hashchange', change)
  }, [])

  const [, page = '', param = ''] = route.split('/')
  const active = page === 'dish' ? origin.current : ['recipe', 'prototypes'].includes(page) ? 'explore' : page
  useEffect(() => { document.title = `NutriVanta${TITLES[active] ? ` · ${TITLES[active]}` : ''}` }, [active])

  return (
    <MotionConfig reducedMotion="user">
      <a className="skip" href="#main" onClick={e => { e.preventDefault(); document.getElementById('main')?.focus() }}>Skip to content</a>
      <div className={`app-shell ${sidebarOpen ? 'side-open' : 'side-closed'}`}>
        <aside className={`side ${sidebarOpen ? 'open' : 'closed'}`} aria-label="Sidebar">
          <div className="side-top">
            <a className="brand" href="#/">
              <Mark />
              <Wordmark className="side-brand-text" />
            </a>
            <button type="button" className="side-toggle" aria-label={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'} onClick={() => setSidebarOpen(o => !o)}>
              {sidebarOpen ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}
            </button>
          </div>
          <nav className="side-nav" aria-label="Main">
            <p className="nav-group">Menu</p>
            {PRIMARY_NAV.map(({ href, label, icon: Icon }) => {
              const on = href === `#/${active}`
              return (
                <a key={href} href={href} aria-current={on ? 'page' : undefined} title={!sidebarOpen ? label : undefined}>
                  {on && <motion.i className="nav-pill" layoutId="nav-pill" transition={{ type: 'spring', stiffness: 420, damping: 36 }} />}
                  <span className="nav-ico" aria-hidden><Icon size={18} strokeWidth={1.85} /></span>
                  <span className="nav-label">{label}</span>
                </a>
              )
            })}
            <p className="nav-group">Explore</p>
            {SECONDARY_NAV.map(({ href, label, icon: Icon }) => {
              const on = href === `#/${active}`
              return (
                <a key={href} href={href} aria-current={on ? 'page' : undefined} title={!sidebarOpen ? label : undefined}>
                  {on && <motion.i className="nav-pill" layoutId="nav-pill" transition={{ type: 'spring', stiffness: 420, damping: 36 }} />}
                  <span className="nav-ico" aria-hidden><Icon size={18} strokeWidth={1.85} /></span>
                  <span className="nav-label">{label}</span>
                </a>
              )
            })}
          </nav>
          <div className="side-me-wrap">
            <a className="side-me" href="#/profile" aria-label="My profile">
              <b aria-hidden>{(account?.profile?.display_name || me.name || me.username || 'You')[0].toUpperCase()}</b>
              <span>{account?.profile?.display_name || me.name || me.username}<small>@{me.username}</small></span>
            </a>
            <button type="button" className="icon-btn ghost" aria-label="Sign out" title="Sign out" onClick={onSignOut}><LogOut size={18} aria-hidden /></button>
          </div>
        </aside>
        <div className="app-main">
      <motion.main id="main" tabIndex={-1} key={route} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28, ease: [0.22, 0.7, 0.2, 1] }}>
        {page === 'ask' ? <Ask />
          : page === 'plan' ? <MyDietPlan />
          : page === 'progress' ? <Progress />
          : page === 'settings' ? <Settings />
          : page === 'about' ? <About />
          : page === 'profile' ? (account ? <Profile account={account} onAccount={onAccount} /> : waiting)
          : page === 'explore' ? <Library query={query} setQuery={setQuery} />
          : page === 'keto' ? <Keto />
          : page === 'dish' ? <DishDetail key={param} id={param} account={account} onAccount={onAccount} from={origin.current} selectedMeal={selectedMeal} />
          : page === 'prototypes' ? <Explore {...{ excluded, setExcluded, featured, setFeatured }} />
          : page === 'recipe' ? <Recipe id={param} excluded={excluded} />
          : page === 'sources' ? <Sources />
          : page === 'dietitian' ? <Dietitian account={account ?? undefined} refreshAccount={refresh} />
          : <Dashboard />}
      </motion.main>
        </div>
      </div>
      <Assistant account={account ?? undefined} refreshAccount={refresh} hidden={page === 'dietitian'} />
      <footer className="foot">
        <div className="foot-in">
          <p className="fine">A demonstration for adults, not medical advice.</p>
          <nav aria-label="About"><a href="#/about">About</a><a href="#/sources">Sources and limits</a></nav>
        </div>
      </footer>
    </MotionConfig>
  )
}

const WELCOMED = 'nv-welcomed'
function App() {
  const [me, setMe] = useState<Me | null>(null)
  // The start page greets a returning person once per visit; signing in or creating an account goes straight to the dashboard.
  const [greet, setGreet] = useState(() => !sessionStorage.getItem(WELCOMED))
  useEffect(() => { sessionStorage.setItem(WELCOMED, '1') }, [])
  useEffect(() => { const f = () => setGreet(false); addEventListener('nv-enter', f); return () => removeEventListener('nv-enter', f) }, [])
  const [route, setRoute] = useState(location.hash || '#/')
  const [failed, setFailed] = useState('')
  useEffect(() => { authApi.me().then(setMe, e => setFailed((e as Error).message)) }, [])
  useEffect(() => {
    const change = () => setRoute(location.hash || '#/')
    addEventListener('hashchange', change)
    return () => removeEventListener('hashchange', change)
  }, [])
  const page = route.split('/')[1] ?? ''
  useEffect(() => { if (me && !me.authenticated) document.title = 'NutriVanta' }, [me])
  if (failed) return <Failure message={`NutriVanta could not start. ${failed}`} retry={() => location.reload()} />
  if (!me) return <Skeleton label="Starting NutriVanta" cards={1} />
  document.documentElement.dataset.member = me.authenticated ? '1' : ''
  const done = (next: Me) => { sessionStorage.setItem(WELCOMED, '1'); setGreet(false); setMe(next); location.hash = '#/' }
  if (!me.authenticated) {
    return page === 'login' ? <Auth mode="login" onDone={done} /> : page === 'register' ? <Auth mode="register" onDone={done} />
      : page === 'about' ? <div className="start"><header className="start-nav"><a className="brand" href="#/"><Mark /><Wordmark /></a><nav aria-label="Account"><a className="btn secondary small" href="#/login">Sign in</a></nav></header><main id="main" tabIndex={-1} className="start-main"><About /></main></div>
      : <Start />
  }
  if (page === 'welcome' || (greet && page === '')) return <Start />
  return <Shell me={me} onSignOut={() => void authApi.logout().then(next => { setMe(next); location.hash = '#/' })} />
}

createRoot(document.getElementById('root')!).render(<App />)
