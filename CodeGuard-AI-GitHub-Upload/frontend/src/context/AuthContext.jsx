import { createContext, useContext, useEffect, useState } from 'react'
import api from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [health, setHealth] = useState(null)

  const refreshHealth = async () => {
    try {
      const res = await api.get('/api/health')
      setHealth(res.data)
    } catch {
      setHealth(null)
    }
  }

  useEffect(() => {
    refreshHealth()
    const token = localStorage.getItem('codeguard_token')
    if (!token) {
      setLoading(false)
      return
    }
    api
      .get('/api/auth/me')
      .then((res) => setUser(res.data.user))
      .catch(() => {
        localStorage.removeItem('codeguard_token')
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  const saveSession = (token, userData) => {
    localStorage.setItem('codeguard_token', token)
    setUser(userData)
  }

  const login = async (email, password) => {
    const res = await api.post('/api/auth/login', { email, password })
    saveSession(res.data.token, res.data.user)
    return res.data.user
  }

  const register = async (name, email, password) => {
    const res = await api.post('/api/auth/register', { name, email, password })
    saveSession(res.data.token, res.data.user)
    return res.data.user
  }

  const demoLogin = async () => {
    const res = await api.post('/api/auth/demo')
    saveSession(res.data.token, res.data.user)
    return res.data.user
  }

  const logout = () => {
    localStorage.removeItem('codeguard_token')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, health, refreshHealth, login, register, demoLogin, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
