import { AlertCircle } from 'lucide-react'

export default function IntegrityBanner({ title, message }) {
  return (
    <div className="rounded-lg border border-[#5b4827] bg-[#211b11] px-4 py-3 text-sm text-[#e8d5b5]">
      <div className="flex items-start gap-3">
        <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-[#d98a2b]" />
        <div>
          {title && <p className="font-semibold text-[#f1deb8]">{title}</p>}
          <p className="text-xs leading-relaxed text-[#d9c8aa] mt-0.5">{message}</p>
        </div>
      </div>
    </div>
  )
}
