import { useEffect, useRef } from 'react'

/**
 * Animated neural-connection field used behind the hero.
 * Pure canvas, no dependencies; pauses when the tab is hidden and
 * renders a static frame when the user prefers reduced motion.
 */
export function NeuralField({ className = '', density = 46, opacity = 0.55 }) {
  const canvasRef = useRef(null)
  const frameRef = useRef(0)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const context = canvas.getContext('2d')
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    let width = 0
    let height = 0
    let nodes = []
    let raf = 0

    const resize = () => {
      const rect = canvas.getBoundingClientRect()
      const ratio = Math.min(window.devicePixelRatio || 1, 2)
      width = rect.width
      height = rect.height
      canvas.width = Math.max(1, Math.floor(width * ratio))
      canvas.height = Math.max(1, Math.floor(height * ratio))
      context.setTransform(ratio, 0, 0, ratio, 0, 0)
      const count = Math.min(density, Math.max(18, Math.floor((width * height) / 26000)))
      nodes = Array.from({ length: count }, () => ({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.22,
        vy: (Math.random() - 0.5) * 0.22,
        r: 0.9 + Math.random() * 1.9,
        teal: Math.random() > 0.5,
      }))
    }

    const draw = (animate = true) => {
      context.clearRect(0, 0, width, height)
      const isDark = document.documentElement.dataset.theme === 'dark'
      // MunGPT ships a single light theme; the dark branch is kept so the
      // canvas stays correct if the palette is ever re-themed.
      const glow = context.createRadialGradient(width * 0.62, height * 0.42, 10, width * 0.62, height * 0.42, width * 0.6)
      if (isDark) {
        glow.addColorStop(0, 'rgba(45,212,191,0.14)')
        glow.addColorStop(0.5, 'rgba(91,141,239,0.10)')
      } else {
        glow.addColorStop(0, 'rgba(59,118,246,0.12)')
        glow.addColorStop(0.5, 'rgba(18,179,166,0.08)')
      }
      glow.addColorStop(1, 'rgba(255,255,255,0)')
      context.fillStyle = glow
      context.fillRect(0, 0, width, height)

      const tealStroke = isDark ? '45,212,191' : '14,150,160'
      const blueDot = isDark ? '125,211,252' : '59,118,246'

      for (let i = 0; i < nodes.length; i += 1) {
        const a = nodes[i]
        if (animate) {
          a.x += a.vx
          a.y += a.vy
          if (a.x < -20) a.x = width + 20
          if (a.x > width + 20) a.x = -20
          if (a.y < -20) a.y = height + 20
          if (a.y > height + 20) a.y = -20
        }
        for (let j = i + 1; j < nodes.length; j += 1) {
          const b = nodes[j]
          const dx = a.x - b.x
          const dy = a.y - b.y
          const distance = Math.hypot(dx, dy)
          if (distance < 150) {
            context.strokeStyle = `rgba(${tealStroke},${(1 - distance / 150) * 0.3 * opacity})`
            context.lineWidth = 0.7
            context.beginPath()
            context.moveTo(a.x, a.y)
            context.lineTo(b.x, b.y)
            context.stroke()
          }
        }
      }

      for (const node of nodes) {
        context.beginPath()
        context.arc(node.x, node.y, node.r, 0, Math.PI * 2)
        context.fillStyle = node.teal
          ? `rgba(${tealStroke},${0.85 * opacity})`
          : `rgba(${blueDot},${0.7 * opacity})`
        context.fill()
      }
    }

    const loop = () => {
      draw(true)
      raf = window.requestAnimationFrame(loop)
    }

    resize()
    if (reduceMotion) {
      draw(false)
    } else {
      loop()
    }

    const onVisibility = () => {
      if (document.hidden) {
        window.cancelAnimationFrame(raf)
        frameRef.current = 0
      } else if (!reduceMotion && !frameRef.current) {
        loop()
      }
    }

    const observer = new ResizeObserver(() => {
      resize()
      if (reduceMotion) draw(false)
    })
    observer.observe(canvas)
    document.addEventListener('visibilitychange', onVisibility)

    return () => {
      window.cancelAnimationFrame(raf)
      observer.disconnect()
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [density, opacity])

  return <canvas ref={canvasRef} className={className} aria-hidden="true" />
}
