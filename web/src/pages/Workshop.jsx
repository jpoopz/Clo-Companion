import { useState, useEffect } from 'react'
import axios from 'axios'
import './Workshop.css'

export default function Workshop() {
  const [name, setName] = useState('')
  const [style, setStyle] = useState('tshirt')
  const [fabric, setFabric] = useState('cotton')
  const [color, setColor] = useState('#ffffff')
  const [generating, setGenerating] = useState(false)
  const [garments, setGarments] = useState([])
  const [result, setResult] = useState(null)

  const styles = ['tshirt', 'pants', 'jacket', 'dress', 'shirt']
  const fabrics = ['cotton', 'silk', 'denim', 'leather', 'wool']

  const loadGarments = async () => {
    try {
      const response = await axios.get('/api/garments/list')
      setGarments(response.data.garments || [])
    } catch (error) {
      console.error('Failed to load garments:', error)
    }
  }

  useEffect(() => {
    loadGarments()
  }, [])

  const handleGenerate = async (e) => {
    e.preventDefault()
    if (!name.trim()) return

    setGenerating(true)
    setResult(null)

    try {
      const response = await axios.post('/api/garments/generate', {
        name,
        style,
        fabric,
        base_color: color
      })

      if (response.data.ok) {
        setResult({ ok: true, message: 'Garment generated successfully!' })
        loadGarments()
        setName('')
      } else {
        setResult({ ok: false, message: response.data.hint || 'Generation failed' })
      }
    } catch (error) {
      setResult({ ok: false, message: error.response?.data?.hint || error.message })
    } finally {
      setGenerating(false)
    }
  }

  return (
    <div className="workshop-page">
      <div className="page-header">
        <h2>Garment Workshop</h2>
        <p>Generate CLO 3D garment templates</p>
      </div>

      <div className="workshop-content">
        <div className="workshop-form">
          <form onSubmit={handleGenerate}>
            <div className="form-group">
              <label>Name</label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="My Awesome Garment"
                required
              />
            </div>

            <div className="form-group">
              <label>Style</label>
              <select value={style} onChange={(e) => setStyle(e.target.value)}>
                {styles.map(s => (
                  <option key={s} value={s}>{s.charAt(0).toUpperCase() + s.slice(1)}</option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label>Fabric</label>
              <select value={fabric} onChange={(e) => setFabric(e.target.value)}>
                {fabrics.map(f => (
                  <option key={f} value={f}>{f.charAt(0).toUpperCase() + f.slice(1)}</option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label>Base Color</label>
              <input
                type="color"
                value={color}
                onChange={(e) => setColor(e.target.value)}
              />
            </div>

            <button type="submit" disabled={generating || !name.trim()} className="primary">
              {generating ? 'Generating...' : 'Generate Garment'}
            </button>
          </form>

          {result && (
            <div className={`result-message ${result.ok ? 'success' : 'error'}`}>
              <strong>{result.ok ? '✓' : '✗'}</strong>
              <span>{result.message}</span>
            </div>
          )}
        </div>

        <div className="garments-list">
          <h3>Generated Garments ({garments.length})</h3>
          <div className="garments-grid">
            {garments.map((garment, idx) => (
              <div key={idx} className="garment-card">
                <div className="garment-preview">
                  {garment.preview_path ? (
                    <img src={`file://${garment.preview_path}`} alt={garment.name} />
                  ) : (
                    <div className="no-preview">No Preview</div>
                  )}
                </div>
                <div className="garment-info">
                  <h4>{garment.name}</h4>
                  <p>{garment.style} • {garment.fabric}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

