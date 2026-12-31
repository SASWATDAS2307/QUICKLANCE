from typing import Dict, List

VAGUE_WORDS: List[str] = [
    "modern",
    "simple",
    "clean",
    "quickly",
    "asap",
    "nice",
    "professional",
    "user-friendly",
    "soon",
    "urgent",
]

NEGATION_TOKENS: List[str] = [
    "no",
    "not",
    "without",
    "skip",
    "don't",
    "dont",
    "never",
]

# 7 Core Checklist Items with regex patterns
CORE_RULES: List[Dict[str, object]] = [
    {
        "id": "deliverable",
        "label": "Deliverable",
        "priority": 1,
        "patterns": [
            r"\b(?:build|create|design|develop|make|deliver|need|want|looking for|compile|write|transcribe)\s+(?:a|an|the|\d+)?\s*[a-z0-9\s\-]{3,45}",
            r"\b(?:website|landing page|mobile app|ios app|android app|python script|api|dashboard|transcript|transcription|video|logo|brand kit|cuda kernel)\b",
        ],
    },
    {
        "id": "deadline",
        "label": "Deadline",
        "priority": 2,
        "patterns": [
            r"\b(?:by|before|due|deadline|until)\s+(?:next\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|today|end of (?:week|month)|eod|eow)\b",
            r"\b(?:by|before|due|deadline(?:\s+is)?)\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?\b",
            r"\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b",
            r"\b(?:within|in)\s+\d+\s+(?:hours?|days?|weeks?|months?)\b",
        ],
    },
    {
        "id": "client_input",
        "label": "Client Input",
        "priority": 3,
        "patterns": [
            r"\b(?:i will|we will|i'll|we'll|client will)\s+(?:provide|send|share|supply|give)\s+[^.!?\n]{3,60}",
            r"\b(?:attached|here is|using our|with our)\s+(?:brand|logo|copy|content|assets|data|audio|video|figma|repo|codebase|csv|pdf)\b",
            r"\b(?:assets|copy|photos|branding|credentials|api key|sample data)\s+(?:ready|provided|included|available)\b",
        ],
    },
    {
        "id": "definition_of_done",
        "label": "Definition of Done",
        "priority": 1,
        "patterns": [
            r"\b(?:users?\s+)?(?:must|should|needs to|has to)\s+(?:be able to|allow|enable|include|support|pass|have|run|deploy|work on)\s+[^.!?\n]{3,80}",
            r"\b(?:that\s+)?(?:scrapes?|exports?|generates?|sends?|syncs?|automates?|uploads?|converts?)\s+[^.!?\n]{3,80}",
            r"\b(?:acceptance criteria|definition of done|success means|ready when|deployed to|hosted on|responsive on)\b[^.!?\n]{0,50}",
        ],
    },
    {
        "id": "budget_payment",
        "label": "Budget / Payment",
        "priority": 4,
        "patterns": [
            r"(?:\$|usd|eur|€|gbp|£|inr|₹)\s*\d[\d,]*(?:\.\d{1,2})?(?:\s*(?:k|per hour|/hr|total|fixed|budget))?",
            r"\b\d[\d,]*\s*(?:dollars|usd|eur|inr|rs)\b",
            r"\b(?:budget|pay|payment|rate|fixed price|hourly)\s*(?:is|of|:)?\s*(?:\$|usd|€|£|₹)?\d[\d,]*\b",
            r"\bpayment\s+(?:needed|required|on delivery|upfront|milestone)\b",
            r"\bnot sure about (?:the )?(?:exact )?budget(?: yet)?\b",
        ],
    },
    {
        "id": "constraints",
        "label": "Constraints",
        "priority": 1,
        "patterns": [
            r"\b(?:must use|only use|built with|written in|stack:|framework:|no\s+\w+|without\s+\w+|cannot use|avoid)\s+[^.!?\n]{2,50}",
            r"\b(?:gdpr|hipaa|wcag|accessible|offline|stateless|python 3|react|vanilla js|mobile-first)\b",
        ],
    },
    {
        "id": "final_approver",
        "label": "Final Approver",
        "priority": 4,
        "patterns": [
            r"\b(?:approver|approved by|sign[- ]?off|signs off|final say|decision maker)\s*(?:is|by|:)?\s*[A-Z]?[a-z]+(?:\s+[A-Z][a-z]+)?",
            r"\b(?:i|my manager|our ceo|the founder|team lead)\s+(?:will|shall)\s+(?:approve|sign off|review)\b",
        ],
    },
]

# 7 Project Types with structured type-specific rule definitions
PROJECT_TYPES: Dict[str, Dict[str, object]] = {
    "Website": {
        "keywords": ["website", "landing page", "web app", "html", "css", "seo", "shopify", "wordpress", "homepage", "contact form", "site"],
        "rules": [
            {
                "id": "web_pages_sections",
                "label": "Pages / Sections",
                "category": "Feature",
                "priority": 1,
                "patterns": [
                    r"\b(?:\d+[- ]pages?|home\s*page|landing page|menu page|about page|contact page|pricing page|checkout)\b",
                    r"\bwith\s+(?:a\s+)?(?:menu|contact form|gallery|blog|cart|faq)\b",
                ],
                "question": "Which specific pages or sections should be included on the website?",
                "reason": "Website page/section breakdown was not specified.",
            },
            {
                "id": "web_responsive_seo",
                "label": "Responsive & SEO",
                "category": "Technical Requirement",
                "priority": 2,
                "patterns": [
                    r"\b(?:responsive|mobile[- ]friendly|mobile[- ]first|seo|meta tags|accessibility|wcag)\b",
                ],
                "question": "Does the site need mobile responsiveness, SEO metadata, or accessibility compliance?",
                "reason": "Responsive design and SEO requirements were not confirmed.",
            },
            {
                "id": "web_hosting_domain",
                "label": "Hosting & Domain",
                "category": "Technical Requirement",
                "priority": 3,
                "patterns": [
                    r"\b(?:hosting|hosted on|domain|dns|vercel|netlify|render|cloudflare|shopify|wordpress|cpanel)\b",
                ],
                "question": "Where will the website be hosted, and do you already own the domain?",
                "reason": "Hosting platform and domain setup were not mentioned.",
            },
        ],
    },
    "Mobile App": {
        "keywords": ["mobile app", "ios", "android", "react native", "flutter", "app store", "play store"],
        "rules": [
            {
                "id": "mobile_platforms",
                "label": "Target Platforms (iOS / Android)",
                "category": "Technical Requirement",
                "priority": 1,
                "patterns": [
                    r"\b(?:ios and android|ios\s*/\s*android|both platforms|ios only|android only|ios|android|react native|flutter)\b",
                ],
                "question": "Should the mobile app target iOS, Android, or both platforms?",
                "reason": "Target mobile OS platforms were not specified.",
            },
            {
                "id": "mobile_offline_auth",
                "label": "Auth / Offline / Push",
                "category": "Feature",
                "priority": 2,
                "patterns": [
                    r"\b(?:offline mode|offline|push notifications?|login|auth|authentication|biometric|face id)\b",
                ],
                "question": "Do you need user authentication, offline mode, or push notifications?",
                "reason": "Core mobile app capabilities (auth, offline, push) were not confirmed.",
            },
            {
                "id": "mobile_store_release",
                "label": "App Store / Play Store Submission",
                "category": "Technical Requirement",
                "priority": 3,
                "patterns": [
                    r"\b(?:app store|play store|testflight|apk|ipa|store submission|publish)\b",
                ],
                "question": "Do you need help with App Store / Google Play submission, or just the source build?",
                "reason": "Store submission scope was not mentioned.",
            },
        ],
    },
    "Python Dev": {
        "keywords": ["python", "fastapi", "django", "flask", "script", "scraper", "automation", "pandas", "api"],
        "rules": [
            {
                "id": "py_runtime_stack",
                "label": "Python Version & Framework",
                "category": "Technical Requirement",
                "priority": 1,
                "patterns": [
                    r"\b(?:python\s*3(?:\.\d+)?|fastapi|django|flask|pandas|playwright|selenium|pydantic)\b",
                ],
                "question": "Which Python version and frameworks/libraries are required or preferred?",
                "reason": "Python runtime version or framework preference was not specified.",
            },
            {
                "id": "py_io_format",
                "label": "Input / Output & CLI/API",
                "category": "Feature",
                "priority": 2,
                "patterns": [
                    r"\b(?:csv|json|xml|parquet|sqlite|postgres|rest api|webhook|cli|command[- ]line|endpoint)\b",
                ],
                "question": "What input/output formats (e.g., CSV, JSON, REST API, CLI) should the script/service support?",
                "reason": "Data input/output interface was not confirmed.",
            },
            {
                "id": "py_tests_deploy",
                "label": "Tests & Deployment Target",
                "category": "Technical Requirement",
                "priority": 3,
                "patterns": [
                    r"\b(?:pytest|unit tests?|docker|lambda|render|heroku|ec2|cron|stateless)\b",
                ],
                "question": "Are automated unit tests, Docker packaging, or cloud deployment required?",
                "reason": "Testing and deployment expectations were not specified.",
            },
        ],
    },
    "Audio Transcript": {
        "keywords": ["transcript", "transcription", "audio", "podcast", "interview", "mp3", "wav", "timestamps", "speaker"],
        "rules": [
            {
                "id": "audio_format_duration",
                "label": "Audio Format & Duration",
                "category": "Technical Requirement",
                "priority": 1,
                "patterns": [
                    r"\b(?:\d+[- ]?(?:min|minute|minutes|hour|hours|hr)|mp3|wav|m4a|flac|ogg)\b",
                ],
                "question": "What is the total audio duration and file format (e.g., MP3, WAV)?",
                "reason": "Audio duration or file format was not confirmed.",
            },
            {
                "id": "audio_speakers_timestamps",
                "label": "Speaker Labels & Timestamps",
                "category": "Feature",
                "priority": 2,
                "patterns": [
                    r"\b(?:speaker labels?|speaker diarization|timestamps?|timecodes?)\b",
                ],
                "question": "Do you need speaker labels and periodic timestamps included?",
                "reason": "Speaker labeling and timestamp requirements were not specified.",
            },
            {
                "id": "audio_verbatim_style",
                "label": "Verbatim vs. Clean Read",
                "category": "Feature",
                "priority": 3,
                "patterns": [
                    r"\b(?:verbatim|clean read|edited transcript|filler words|srt|vtt|docx|txt)\b",
                ],
                "question": "Should the transcript be strict verbatim or clean-read, and what output format (DOCX/TXT/SRT) do you prefer?",
                "reason": "Transcription style and output format were not confirmed.",
            },
        ],
    },
    "Video/Research": {
        "keywords": ["video", "edit", "youtube", "reels", "shorts", "research", "report", "literature", "citations"],
        "rules": [
            {
                "id": "vr_deliverable_specs",
                "label": "Resolution / Aspect Ratio / Length",
                "category": "Technical Requirement",
                "priority": 1,
                "patterns": [
                    r"\b(?:1080p|4k|16:9|9:16|vertical|horizontal|\d+\s*(?:words|pages|minutes|mins))\b",
                ],
                "question": "What target resolution, aspect ratio, or report length is required?",
                "reason": "Video/research format specifications were not confirmed.",
            },
            {
                "id": "vr_captions_citations",
                "label": "Captions / Citations / B-Roll",
                "category": "Feature",
                "priority": 2,
                "patterns": [
                    r"\b(?:captions?|subtitles?|b-roll|motion graphics|citations?|apa|mla|bibtex|references)\b",
                ],
                "question": "Do you need captions/motion graphics (for video) or a specific citation style (for research)?",
                "reason": "Editing features or citation standards were not specified.",
            },
            {
                "id": "vr_source_material",
                "label": "Source Footage / Primary Sources",
                "category": "Technical Requirement",
                "priority": 3,
                "patterns": [
                    r"\b(?:raw footage|source footage|google drive|dropbox|peer[- ]reviewed|arxiv|pubmed)\b",
                ],
                "question": "Where is the raw footage hosted, or which source databases should be prioritized?",
                "reason": "Source material location or scope was not mentioned.",
            },
        ],
    },
    "CUDA/GPU": {
        "keywords": ["cuda", "gpu", "kernel", "triton", "pytorch", "tensor", "vram", "nccl", "nvidia"],
        "rules": [
            {
                "id": "cuda_target_arch",
                "label": "Target GPU Architecture",
                "category": "Technical Requirement",
                "priority": 1,
                "patterns": [
                    r"\b(?:a100|h100|rtx\s*\d{4}|v100|t4|l4|ampere|hopper|ada|sm_\d{2}|nvidia gpu|cuda\s*\d+(?:\.\d+)?)\b",
                ],
                "question": "Which target NVIDIA GPU architecture(s) and CUDA toolkit version must be supported?",
                "reason": "Target GPU architecture and CUDA version were not specified.",
            },
            {
                "id": "cuda_precision_perf",
                "label": "Precision & Benchmark Baseline",
                "category": "Technical Requirement",
                "priority": 1,
                "patterns": [
                    r"\b(?:fp16|bf16|fp32|fp8|int8|tf32|benchmark baseline|latency|throughput|tflops|vram)\b",
                ],
                "question": "What numerical precision (FP16/BF16/FP32) and speedup/latency benchmark baseline define success?",
                "reason": "Numerical precision and performance targets were not confirmed.",
            },
            {
                "id": "cuda_integration",
                "label": "Framework Integration",
                "category": "Feature",
                "priority": 2,
                "patterns": [
                    r"\b(?:pytorch|triton|pybind11|torch\.compile|custom op|tensorrt|onnx)\b",
                ],
                "question": "Should the kernel be exposed as a PyTorch C++/Triton extension or standalone CUDA library?",
                "reason": "Host framework integration was not confirmed.",
            },
        ],
    },
    "Logo/Design": {
        "keywords": ["logo", "brand", "figma", "ui/ux", "mockup", "wireframe", "poster", "svg", "illustrator"],
        "rules": [
            {
                "id": "design_file_formats",
                "label": "Deliverable File Formats",
                "category": "Technical Requirement",
                "priority": 1,
                "patterns": [
                    r"\b(?:svg|png|pdf|eps|ai|figma|psd|vector)\b",
                ],
                "question": "Which final file formats do you need (e.g., SVG vector, PNG, Figma source)?",
                "reason": "Required design export formats were not specified.",
            },
            {
                "id": "design_brand_specs",
                "label": "Color Palette & Typography",
                "category": "Feature",
                "priority": 2,
                "patterns": [
                    r"\b(?:color palette|hex|brand guidelines?|typography|fonts?|dark mode|light mode)\b",
                ],
                "question": "Do you have an existing color palette, font preferences, or brand guidelines to follow?",
                "reason": "Visual direction (colors/typography) was not confirmed.",
            },
            {
                "id": "design_revisions",
                "label": "Concepts & Revision Rounds",
                "category": "Feature",
                "priority": 3,
                "patterns": [
                    r"\b(?:\d+\s+concepts?|\d+\s+revisions?|unlimited revisions?)\b",
                ],
                "question": "How many initial design concepts and revision rounds should be included?",
                "reason": "Concept count and revision limits were not mentioned.",
            },
        ],
    },
}
