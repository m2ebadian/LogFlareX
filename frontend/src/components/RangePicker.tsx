interface Option {
  label: string
  value: number | null
}

interface Props {
  options: Option[]
  value: number | null
  onChange: (value: number | null) => void
  label: string
}

export default function RangePicker({ options, value, onChange, label }: Props) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.label}
          type="button"
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}
