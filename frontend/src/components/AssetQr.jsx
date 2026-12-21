// QR label for an asset. Scanning it opens this asset's page in the app,
// so whoever finds a laptop can see who it belongs to (after signing in).
import { useEffect, useState } from 'react'
import QRCode from 'qrcode'

export default function AssetQr({ asset }) {
  const [src, setSrc] = useState('')
  const link = `${window.location.origin}/assets/${asset.id}`

  useEffect(() => {
    QRCode.toDataURL(link, { margin: 1, width: 336, errorCorrectionLevel: 'M' }).then(setSrc).catch(() => setSrc(''))
  }, [link])

  return (
    <section className="card card-pad qr-print">
      <h2 className="section-title">Asset label</h2>
      <div className="qr-box">
        {src ? <img src={src} alt={`QR code linking to asset ${asset.asset_code}`} /> : <p className="muted small">Generating…</p>}
        <strong className="mono">{asset.asset_code}</strong>
        <span className="small">{asset.asset_name}</span>
        <span className="muted small mono">S/N {asset.serial_number}</span>
        <button className="btn btn-small" onClick={() => window.print()}>Print label</button>
      </div>
    </section>
  )
}
