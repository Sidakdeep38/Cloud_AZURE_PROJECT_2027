import { useEffect, useRef, useState } from 'react'
import './layout.css'
import './App.css'

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const AUTH_STORAGE_KEY = 'image-recipe-predictor-auth'
const PREVIOUS_AUTH_STORAGE_KEY = 'mise-auth'

function Icon({ name, size = 18 }) {
  const props = { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true }
  const paths = {
    spark: <><path d="m12 3 1.5 6.5L20 12l-6.5 1.5L12 20l-1.5-6.5L4 12l6.5-2.5L12 3Z" /><path d="m19 3 .7 2.3L22 6l-2.3.7L19 9l-.7-2.3L16 6l2.3-.7L19 3Z" /></>,
    image: <><rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="8.5" cy="9" r="1.5" /><path d="m21 15-5-5L5 20" /></>,
    camera: <><path d="M14 5h-4L8 7H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2-2Z" /><circle cx="12" cy="13" r="3" /></>,
    upload: <><path d="M12 16V4m0 0L7 9m5-5 5 5" /><path d="M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" /></>,
    book: <><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v17H6.5A2.5 2.5 0 0 0 4 22V5.5Z" /><path d="M4 18a2.5 2.5 0 0 1 2.5-2.5H20M8 7h7" /></>,
    lock: <><rect x="4" y="10" width="16" height="11" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2" /></>,
    logout: <><path d="M10 17l5-5-5-5m5 5H3" /><path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6" /></>,
    arrow: <><path d="M5 12h14m-6-6 6 6-6 6" /></>,
    close: <><path d="m18 6-12 12M6 6l12 12" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    alert: <><path d="M12 9v4m0 4h.01" /><path d="M10.3 3.9 2.5 18a2 2 0 0 0 1.8 3h15.4a2 2 0 0 0 1.8-3l-7.8-14.1a2 2 0 0 0-3.4 0Z" /></>,
    chevron: <path d="m9 18 6-6-6-6" />,
    leaf: <><path d="M20 4c-8 0-14 3-14 10a6 6 0 0 0 6 6c7 0 8-8 8-16Z" /><path d="M4 21c2-5 6-8 12-11" /></>,
  }
  return <svg {...props}>{paths[name] || paths.spark}</svg>
}

async function api(path, { token, ...options } = {}) {
  const headers = new Headers(options.headers || {})
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`)
  return data
}

async function storedImagePreview(token, imageId) {
  const response = await fetch(`${API_BASE}/images/${encodeURIComponent(imageId)}/content`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new Error(data.detail || `Could not load image (${response.status})`)
  }
  return URL.createObjectURL(await response.blob())
}

function Brand() {
  return <span className="brand"><span className="brand-mark"><Icon name="spark" size={16} /></span><span>Image to Recipe</span></span>
}

function AuthScreen({ onAuthenticated }) {
  const [mode, setMode] = useState('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const data = await api(`/auth/${mode === 'signup' ? 'register' : 'login'}`, { method: 'POST', body: JSON.stringify({ username, password }) })
      onAuthenticated(data)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  return <main className="auth-page">
    <section className="auth-visual">
      <div className="visual-topline"><span className="brand-mark"><Icon name="spark" size={16} /></span><span>PLATE / 01</span></div>
      <div className="visual-copy"><span className="eyebrow light-eyebrow">FROM IMAGE TO TABLE</span><h1>Good food<br />starts with<br /><em>a closer look.</em></h1><p>Turn a meal photo into a thoughtful recipe, made for your kitchen.</p></div>
      <div className="visual-caption"><span className="caption-line" />A little inspiration, beautifully served.</div>
    </section>
    <section className="auth-panel">
      <Brand />
      <div className="auth-content"><span className="eyebrow">YOUR PERSONAL RECIPE DESK</span><h2>{mode === 'signup' ? 'Make room at the table.' : 'Welcome back.'}</h2><p className="auth-subtitle">{mode === 'signup' ? 'Create an account to keep your image library and recipes together.' : 'Sign in to pick up where your appetite left off.'}</p>
        <form className="auth-form" onSubmit={submit}>
          <label htmlFor="username">Username</label><input id="username" autoComplete="username" minLength={3} maxLength={100} required value={username} onChange={(event) => setUsername(event.target.value)} placeholder="e.g. alex.cooks" />
          <label htmlFor="password">Password</label><input id="password" type="password" autoComplete={mode === 'signup' ? 'new-password' : 'current-password'} minLength={mode === 'signup' ? 8 : 1} required value={password} onChange={(event) => setPassword(event.target.value)} placeholder={mode === 'signup' ? 'At least 8 characters' : 'Your password'} />
          {error && <div className="form-error"><Icon name="alert" size={16} />{error}</div>}
          <button className="button button-dark auth-submit" disabled={busy}>{busy ? 'One moment…' : mode === 'signup' ? 'Create account' : 'Sign in'} <Icon name="arrow" size={17} /></button>
        </form>
        <p className="auth-switch">{mode === 'signup' ? 'Already have an account?' : 'New here?'} <button type="button" onClick={() => { setMode(mode === 'signup' ? 'login' : 'signup'); setError('') }}>{mode === 'signup' ? 'Sign in' : 'Create an account'}</button></p>
      </div>
      <div className="auth-foot"><span>IMAGE-LED COOKING</span><span>EST. FOR CURIOUS EATERS</span></div>
    </section>
  </main>
}

function CameraDialog({ onCapture, onClose }) {
  const videoRef = useRef(null)
  const streamRef = useRef(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    navigator.mediaDevices?.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false }).then((stream) => {
      if (!active) return stream.getTracks().forEach((track) => track.stop())
      streamRef.current = stream
      if (videoRef.current) videoRef.current.srcObject = stream
    }).catch(() => setError('Camera access is unavailable. Check browser permissions or choose an image file instead.'))
    return () => { active = false; streamRef.current?.getTracks().forEach((track) => track.stop()) }
  }, [])
  function capture() {
    const video = videoRef.current
    if (!video?.videoWidth) return
    const canvas = document.createElement('canvas')
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
    canvas.getContext('2d').drawImage(video, 0, 0)
    canvas.toBlob((blob) => blob && onCapture(new File([blob], `recipe-capture-${Date.now()}.jpg`, { type: 'image/jpeg' })), 'image/jpeg', 0.92)
  }
  return <div className="modal-scrim" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><section className="camera-modal" role="dialog" aria-modal="true" aria-labelledby="camera-title"><div className="modal-heading"><div><span className="eyebrow">CAPTURE A DISH</span><h2 id="camera-title">Take a photo</h2></div><button className="icon-button" onClick={onClose} aria-label="Close camera"><Icon name="close" /></button></div>{error ? <div className="camera-error"><Icon name="alert" />{error}</div> : <video ref={videoRef} autoPlay playsInline muted className="camera-view" />}<div className="camera-actions"><span className="camera-note">Use natural light where you can.</span><button className="button button-dark" onClick={capture} disabled={Boolean(error)}><Icon name="camera" /> Capture image</button></div></section></div>
}

function PasswordDialog({ token, onClose, onChanged }) {
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    try { await api('/users/me/password', { token, method: 'PUT', body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }) }); onChanged() }
    catch (requestError) { setError(requestError.message) }
    finally { setBusy(false) }
  }
  return <div className="modal-scrim" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><section className="password-modal" role="dialog" aria-modal="true" aria-labelledby="password-title"><div className="modal-heading"><div><span className="eyebrow">ACCOUNT SECURITY</span><h2 id="password-title">Update password</h2></div><button className="icon-button" onClick={onClose} aria-label="Close"><Icon name="close" /></button></div><form className="auth-form" onSubmit={submit}><label htmlFor="current-password">Current password</label><input id="current-password" type="password" autoComplete="current-password" required value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} /><label htmlFor="new-password">New password</label><input id="new-password" type="password" minLength={8} autoComplete="new-password" required value={newPassword} onChange={(event) => setNewPassword(event.target.value)} />{error && <div className="form-error"><Icon name="alert" size={16} />{error}</div>}<button className="button button-dark auth-submit" disabled={busy}>{busy ? 'Updating…' : 'Save new password'} <Icon name="arrow" size={17} /></button></form></section></div>
}

function ResultPanel({ result, imageUrl }) {
  const classification = result.classification || {}
  const recipe = result.recipe || {}
  const hasRecipe = Boolean(recipe.is_valid_dish || recipe.dish_name)
  return <section className="result-section" aria-live="polite">
    <div className="section-heading result-heading"><div><span className="eyebrow">YOUR IMAGE, DECODED</span><h2>Here’s what we found</h2></div><span className="result-status"><span className="status-dot" /> ANALYSIS COMPLETE</span></div>
    <div className="result-grid">
      <article className="identification-panel">
        {imageUrl ? <img className="result-image" src={imageUrl} alt={`Uploaded image classified as ${classification.dish_name || 'food'}`} /> : <div className="result-image result-image-empty"><Icon name="image" size={30} /><span>Image preview unavailable</span></div>}
        <div className="result-kicker"><Icon name="spark" size={15} /> VISUAL IDENTIFICATION</div>
        {classification.is_food ? <><h3>{classification.dish_name || 'Dish detected'}</h3><p className="classification-cuisine">{classification.cuisine || 'Cuisine unknown'} <span>·</span> {classification.dish_type || 'Food'}</p><div className="confidence-row"><span>Confidence</span><strong>{classification.confidence || '—'}</strong></div>{classification.observations && <p className="observations">{classification.observations}</p>}</> : <div className="not-food"><Icon name="alert" /><p>{result.recipe_text || 'This image could not be identified as food.'}</p></div>}
        <div className="image-id">IMAGE ID <code>{result.image_id}</code></div>
      </article>
      {hasRecipe ? <article className="recipe-panel">
        <header className="recipe-header"><div><span className="eyebrow">READY TO COOK</span><h3>{recipe.dish_name || classification.dish_name || 'Your recipe'}</h3></div><span className="serving-chip">{recipe.servings || 2} servings</span></header>
        <div className="recipe-meta"><span><Icon name="clock" size={14} /> Prep {recipe.prep_minutes ?? '—'} min</span><span>Cook {recipe.cook_minutes ?? '—'} min</span></div>
        <div className="recipe-content-grid">
          <section className="recipe-ingredients"><h4>Ingredients <span>{recipe.ingredients?.length || 0} items</span></h4><ul className="ingredient-list">{(recipe.ingredients || []).map((item, index) => <li key={`${item.name}-${index}`}><span>{item.name}</span><strong>{item.quantity}</strong></li>)}</ul></section>
          <section className="recipe-method"><h4>Method <span>{recipe.steps?.length || 0} steps</span></h4><ol className="method-list">{(recipe.steps || []).map((step, index) => <li key={`${index}-${step}`}><span>{String(index + 1).padStart(2, '0')}</span><p>{step.replace(/^\d+[.)]\s*/, '')}</p></li>)}</ol></section>
        </div>
        {recipe.possible_allergens?.length > 0 && <p className="allergen-note">Possible allergens: {recipe.possible_allergens.join(', ')}</p>}
        {recipe.safety_notes?.length > 0 && <p className="safety-note"><Icon name="alert" size={15} /> {recipe.safety_notes.join(' ')}</p>}
        {recipe.tips?.length > 0 && <p className="recipe-tip"><strong>Cook’s note</strong> {recipe.tips.join(' ')}</p>}
      </article> : classification.is_food && result.recipe_text && <article className="recipe-panel recipe-note-only"><div className="result-kicker"><Icon name="book" size={15} /> RECIPE</div><p>{result.recipe_text}</p></article>}
    </div>
  </section>
}

function Dashboard({ auth, onLogout }) {
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [servings, setServings] = useState(2)
  const [result, setResult] = useState(null)
  const [resultImageUrl, setResultImageUrl] = useState('')
  const [imageIds, setImageIds] = useState([])
  const [apiOnline, setApiOnline] = useState(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [cameraOpen, setCameraOpen] = useState(false)
  const [passwordOpen, setPasswordOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [dragging, setDragging] = useState(false)
  const fileInputRef = useRef(null)
  const previewUrlRef = useRef('')
  const resultImageUrlRef = useRef('')

  useEffect(() => () => {
    if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current)
    if (resultImageUrlRef.current) URL.revokeObjectURL(resultImageUrlRef.current)
  }, [])
  useEffect(() => { api('/users/me/images', { token: auth.token }).then((data) => setImageIds(data.image_ids || [])).catch((requestError) => setMessage(requestError.message)) }, [auth.token])
  useEffect(() => { api('/health').then(() => setApiOnline(true)).catch(() => setApiOnline(false)) }, [])

  function chooseFile(file) {
    if (!file) return
    setError(''); setResult(null)
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) return setError('Choose a JPG, PNG, or WEBP image.')
    if (file.size > 10 * 1024 * 1024) return setError('Images must be 10 MB or smaller.')
    if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current)
    previewUrlRef.current = URL.createObjectURL(file)
    setPreviewUrl(previewUrlRef.current)
    setSelectedFile(file)
  }
  function replaceResultImage(url) {
    if (resultImageUrlRef.current) URL.revokeObjectURL(resultImageUrlRef.current)
    resultImageUrlRef.current = url
    setResultImageUrl(url)
  }
  async function analyzeImage(imageId) {
    setBusy(true); setError(''); setMessage('The image is being classified and your recipe is being prepared…')
    try {
      const [data, imageUrl] = await Promise.all([
        api(`/recipes/${encodeURIComponent(imageId)}`, { token: auth.token, method: 'POST', body: JSON.stringify({ servings }) }),
        storedImagePreview(auth.token, imageId).catch(() => ''),
      ])
      replaceResultImage(imageUrl)
      setResult(data); setMessage(''); window.setTimeout(() => document.getElementById('recipe-result')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 80)
    } catch (requestError) { setError(requestError.message); setMessage('') }
    finally { setBusy(false) }
  }
  async function uploadAndAnalyze(event) {
    event.preventDefault()
    if (!selectedFile || busy) return
    setBusy(true); setError(''); setResult(null); setMessage('Uploading your image…')
    try {
      const form = new FormData(); form.append('image', selectedFile)
      const uploaded = await api('/images/upload', { token: auth.token, method: 'POST', body: form })
      setImageIds((current) => [uploaded.image_id, ...current]); setMessage('Image stored. Identifying the dish and writing your recipe…')
      const [data, imageUrl] = await Promise.all([
        api(`/recipes/${encodeURIComponent(uploaded.image_id)}`, { token: auth.token, method: 'POST', body: JSON.stringify({ servings }) }),
        storedImagePreview(auth.token, uploaded.image_id).catch(() => ''),
      ])
      replaceResultImage(imageUrl)
      setResult(data); setMessage(''); window.setTimeout(() => document.getElementById('recipe-result')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 80)
    } catch (requestError) { setError(requestError.message); setMessage('') }
    finally { setBusy(false) }
  }
  function passwordChanged() { setPasswordOpen(false); setMessage('Password updated. Please sign in again.'); window.setTimeout(onLogout, 800) }

  return <div className="app-shell"><aside className="sidebar"><a className="brand" href="#top"><span className="brand-mark"><Icon name="spark" size={16} /></span><span className="brand-name">Image to Recipe Predictor</span></a><div className="workspace-label">YOUR WORKSPACE</div><nav className="side-nav" aria-label="Main navigation"><a className="nav-item active" href="#studio"><Icon name="spark" /> Recipe studio</a><a className="nav-item" href="#library"><Icon name="image" /> Image library <span className="nav-count">{imageIds.length}</span></a></nav><div className="sidebar-project"><span className="eyebrow">THE PROJECT</span><div className="project-icon"><Icon name="leaf" size={19} /></div><h3>From photo<br />to plate.</h3><p>A visual food companion that turns inspiration into a practical recipe.</p><div className="project-rule"><span /> IMAGE → RECIPE</div></div><div className="sidebar-bottom"><span className={`online-dot ${apiOnline === false ? 'offline-dot' : ''}`} /> {apiOnline === null ? 'CHECKING SERVICES' : apiOnline ? 'SERVICES READY' : 'API OFFLINE'} <span className="version-label">v1.0</span></div></aside>
    <main className="main-area" id="top"><header className="topbar"><div className="breadcrumb">WORKSPACE <Icon name="chevron" size={13} /> <strong>Recipe studio</strong></div><div className="topbar-actions"><span className={`api-indicator ${apiOnline === false ? 'api-offline' : ''}`}><span /> {apiOnline === null ? 'CHECKING API' : apiOnline ? 'API CONNECTED' : 'API OFFLINE'}</span><div className="account-menu-wrap"><button className="account-trigger" onClick={() => setMenuOpen(!menuOpen)} aria-expanded={menuOpen}><span className="avatar">{auth.username.slice(0, 1).toUpperCase()}</span><span className="account-name">{auth.username}</span><span className="caret">⌄</span></button>{menuOpen && <div className="account-menu"><button onClick={() => { setPasswordOpen(true); setMenuOpen(false) }}><Icon name="lock" size={16} /> Update password</button><button onClick={onLogout}><Icon name="logout" size={16} /> Sign out</button></div>}</div></div></header>
      <div className="page-content" id="studio"><section className="intro-row"><div><span className="eyebrow">A MORE DELICIOUS KIND OF DISCOVERY</span><h1>What’s on your<br className="desktop-break" /> <em>plate today?</em></h1><p>Bring a food photo. Leave with a recipe worth making.</p></div><div className="intro-index"><span>01</span><span className="index-line" /><span>IMAGE TO RECIPE</span></div></section>
        <section className="studio-layout"><form className="capture-panel" onSubmit={uploadAndAnalyze}><div className="panel-topline"><div><span className="eyebrow">01 / ADD AN IMAGE</span><h2>Start with a dish</h2></div><span className="optional-tag">JPG · PNG · WEBP</span></div><label className={`drop-zone ${previewUrl ? 'has-image' : ''} ${dragging ? 'is-dragging' : ''}`} htmlFor="image-file" onDragOver={(event) => { event.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); chooseFile(event.dataTransfer.files?.[0]) }}>{previewUrl ? <><img className="image-preview" src={previewUrl} alt="Selected dish preview" /><span className="preview-edit"><Icon name="image" size={15} /> Change image</span></> : <><span className="upload-emblem"><Icon name="image" size={24} /></span><strong>Drop your dish photo here</strong><span className="drop-support">or browse from your device</span><span className="drop-limit">Maximum file size 10 MB</span></>}</label><input ref={fileInputRef} id="image-file" className="visually-hidden" type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => chooseFile(event.target.files?.[0])} /><div className="capture-actions"><button className="button button-outline" type="button" onClick={() => fileInputRef.current?.click()}><Icon name="upload" /> Browse files</button><button className="button button-outline" type="button" onClick={() => setCameraOpen(true)}><Icon name="camera" /> Open camera</button></div><div className="panel-divider"><span>RECIPE SETTINGS</span></div><div className="servings-row"><div><strong>Servings</strong><span>Adjust ingredient amounts</span></div><div className="stepper"><button type="button" onClick={() => setServings(Math.max(1, servings - 1))} aria-label="Decrease servings">−</button><output>{servings}</output><button type="button" onClick={() => setServings(Math.min(20, servings + 1))} aria-label="Increase servings">+</button></div></div>{error && <div className="inline-error"><Icon name="alert" size={16} />{error}</div>}{message && <div className={`inline-message ${busy ? 'is-busy' : ''}`}>{busy && <span className="loader" />}{message}</div>}<button className="button button-green analyze-button" type="submit" disabled={!selectedFile || busy}>{busy ? 'Working on it…' : 'Identify & get recipe'} {!busy && <Icon name="arrow" size={17} />}</button><p className="privacy-note"><Icon name="lock" size={13} /> Your images are saved privately to your account.</p></form>
          <aside className="project-panel"><div className="project-photo" role="img" aria-label="A freshly prepared seasonal meal"><span className="photo-label"><span className="status-dot" /> THE IMAGE-TO-RECIPE METHOD</span></div><div className="project-copy"><span className="eyebrow">A LITTLE ABOUT THIS PROJECT</span><h2>From curiosity<br />to something good.</h2><p>Image to Recipe Predictor identifies a dish from its photo, then builds a useful recipe around what it sees. Simple ingredients, clear steps, and a little more confidence in the kitchen.</p><div className="method-steps"><div><span>01</span><p>See the dish</p></div><div><span>02</span><p>Name the flavors</p></div><div><span>03</span><p>Make it yours</p></div></div></div></aside>
        </section>
        {result && <div id="recipe-result"><ResultPanel result={result} imageUrl={resultImageUrl} /></div>}
        <section className="library-section" id="library"><div className="section-heading"><div><span className="eyebrow">KEPT CLOSE AT HAND</span><h2>Your image library</h2></div><span className="library-total">{String(imageIds.length).padStart(2, '0')} SAVED</span></div>{imageIds.length ? <div className="library-list">{imageIds.map((imageId, index) => <article className="library-item" key={imageId}><span className="library-thumb"><Icon name="image" size={18} /></span><div className="library-details"><strong>Saved dish image</strong><code>{imageId}</code></div><span className="library-sequence">{String(index + 1).padStart(2, '0')}</span><button className="button button-small" onClick={() => analyzeImage(imageId)} disabled={busy}>{busy ? 'Working…' : 'Make recipe'} <Icon name="arrow" size={14} /></button></article>)}</div> : <div className="library-empty"><span className="library-empty-icon"><Icon name="image" size={19} /></span><div><strong>Your saved images will appear here.</strong><p>Each image is linked to your account so you can make its recipe again later.</p></div></div>}</section>
        <footer className="page-footer"><span>IMAGE TO RECIPE PREDICTOR</span><span>MADE FOR THE JOY OF COOKING.</span></footer></div>
    </main>{cameraOpen && <CameraDialog onClose={() => setCameraOpen(false)} onCapture={(file) => { chooseFile(file); setCameraOpen(false) }} />}{passwordOpen && <PasswordDialog token={auth.token} onClose={() => setPasswordOpen(false)} onChanged={passwordChanged} />}</div>
}

function App() {
  const [auth, setAuth] = useState(() => {
    try {
      const savedSession = localStorage.getItem(AUTH_STORAGE_KEY) || localStorage.getItem(PREVIOUS_AUTH_STORAGE_KEY)
      if (!savedSession) return null
      localStorage.setItem(AUTH_STORAGE_KEY, savedSession)
      localStorage.removeItem(PREVIOUS_AUTH_STORAGE_KEY)
      return JSON.parse(savedSession)
    } catch {
      return null
    }
  })
  function signIn(data) { const session = { username: data.username, token: data.access_token }; localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session)); localStorage.removeItem(PREVIOUS_AUTH_STORAGE_KEY); setAuth(session) }
  async function signOut() {
    if (auth?.token) { try { await api('/auth/logout', { token: auth.token, method: 'POST' }) } catch { /* Expired sessions are cleared locally. */ } }
    localStorage.removeItem(AUTH_STORAGE_KEY); localStorage.removeItem(PREVIOUS_AUTH_STORAGE_KEY); setAuth(null)
  }
  return auth?.token ? <Dashboard auth={auth} onLogout={signOut} /> : <AuthScreen onAuthenticated={signIn} />
}

export default App
