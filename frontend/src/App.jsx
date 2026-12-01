import { Suspense, lazy } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout.jsx'
import Landing from './pages/Landing.jsx'
import { Backdrop } from './components/Backdrop.jsx'
import { LoadingMark, Logo } from './components/Logo.jsx'

// Route-level code splitting keeps the first paint of the landing page small.
const Dashboard = lazy(() => import('./pages/Dashboard.jsx'))
const ChatPage = lazy(() => import('./pages/ChatPage.jsx'))
const Compare = lazy(() => import('./pages/Compare.jsx'))
const Analytics = lazy(() => import('./pages/Analytics.jsx'))
const Sources = lazy(() => import('./pages/Sources.jsx'))
const Settings = lazy(() => import('./pages/Settings.jsx'))
const Docs = lazy(() => import('./pages/Docs.jsx'))

function RouteFallback() {
  return (
    <div className="min-h-[60vh] grid place-items-center">
      <LoadingMark label="Loading workspace…" />
    </div>
  )
}

function wrap(element) {
  return <Suspense fallback={<RouteFallback />}>{element}</Suspense>
}

function NotFound() {
  return (
    <div className="min-h-screen grid place-items-center px-6">
      <div className="text-center fade-up">
        <div className="flex justify-center mb-6">
          <Logo size={48} />
        </div>
        <p className="eyebrow mb-3">404</p>
        <h1 className="display text-3xl mb-3">This page is not part of MunGPT</h1>
        <p className="muted mb-6 max-w-md">
          The route you requested does not exist. Return to the platform overview to continue.
        </p>
        <a href="/" className="btn btn-primary">Back to MunGPT</a>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <>
      <Backdrop />
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/app" element={<AppLayout />}>
          <Route index element={wrap(<Dashboard />)} />
          <Route path="chat/:botId" element={wrap(<ChatPage />)} />
          <Route path="compare" element={wrap(<Compare />)} />
          <Route path="analytics" element={wrap(<Analytics />)} />
          <Route path="sources" element={wrap(<Sources />)} />
          <Route path="settings" element={wrap(<Settings />)} />
          <Route path="docs" element={wrap(<Docs />)} />
        </Route>
        <Route path="/dashboard" element={<Navigate to="/app" replace />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  )
}
