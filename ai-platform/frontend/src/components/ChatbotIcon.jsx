export default function ChatbotIcon({ className }) {
  return (
    <svg
      viewBox="0 0 64 64"
      className={className}
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="chatbot-gradient" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#22d3ee" />
          <stop offset="45%" stopColor="#0ea5e9" />
          <stop offset="100%" stopColor="#fbbf24" />
        </linearGradient>
      </defs>
      <circle cx="32" cy="32" r="22" fill="url(#chatbot-gradient)" opacity="0.14" />
      <circle cx="32" cy="32" r="18" fill="currentColor" opacity="0.12" />
      <circle cx="32" cy="32" r="12" stroke="currentColor" strokeWidth="2" opacity="0.65" />
      <path
        d="M24 28c1.6-2.4 4.8-2.4 6.4 0"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        opacity="0.95"
      />
      <path
        d="M40 28c-1.6-2.4-4.8-2.4-6.4 0"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        opacity="0.95"
      />
      <path
        d="M28 38c2.2 1.8 5.8 1.8 8 0"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        opacity="0.95"
      />
      <circle cx="32" cy="32" r="2.5" fill="#fbbf24" opacity="0.95" />
      <g opacity="0.65">
        <circle cx="32" cy="10" r="2.5" fill="#22d3ee" />
        <circle cx="54" cy="32" r="2.5" fill="#fbbf24" />
        <circle cx="10" cy="32" r="2.5" fill="#22d3ee" />
        <circle cx="32" cy="54" r="2.5" fill="#fbbf24" />
      </g>
    </svg>
  );
}
