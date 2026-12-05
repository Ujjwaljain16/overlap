# E7 run: groq:openai/gpt-oss-120b

## Summary

- Emails: 30; written by AI: 25 (83%), passed on the first try: 8, after one retry: 17, fell back to the template: 5
- Latency per email (incl. retry): p50 3498 ms, p95 22312 ms
- Tokens per email: mean 2454
- Words per AI email: mean 79
- Check failures behind fallbacks: why_them: uses …, which the facts don't support × 2, subject: … isn't in the facts it cites × 1, fit: claims experience with …, which isn…s facts × 1, fit: … isn't in the facts it cites × 1, fit: ties … to Microsoft, which the sender…t × 1
- Everything the checker caught, all attempts: intro: uses …, which the facts don't support × 12, subject: uses …, which the facts don't support × 11, fit: claims experience with …, which isn…s facts × 8, fit: … isn't in the facts it cites × 7, ask: … isn't in the facts it cites × 4, why_them: claims an interest in …, which isn…s facts × 4, why_them: uses …, which the facts don't support × 2, subject: … isn't in the facts it cites × 2, fit: ties … to Microsoft, which the sender…t × 2, common_ground: claims experience with …s focus robust apis…t in the sender's facts × 1, common_ground: claims experience with …s focus frontend development…t in the sender's facts × 1, why_them: claims the sender has been following the founder or company × 1, common_ground: uses …, which the facts don't support × 1
- Hand check for unsupported claims: _to do (read every email above)_

## student → Neel Balar (Clueso) · angle: institution
generator **ai** · attempts 2 · 3255 ms · 3001 tokens

**IIT Madras connection – interest in Clueso AI platform**

Hi Neel,

I am a B.Tech CSE student at IIT Madras. We both studied at IIT Madras.

Clueso offers an AI platform that turns screen recordings into polished product videos and documentation, a SaaS generative‑video solution. I built PaperPal, a RAG chatbot over research papers using Python, FastAPI and LangChain, demonstrating relevant AI and backend experience.

Could we schedule a short call or could you direct me to the appropriate person for an SDE internship?

Thanks,
Kavya Menon

Attempt 1 caught: subject: uses 'alumni', which the facts don't support

## student → Prajwal Prakash (Clueso) · angle: institution
generator **template** · attempts 2 · 2846 ms · 2981 tokens · fallback: the AI draft failed the fact checks twice

**Fellow IIT Madras: SDE internship at Clueso?**

Hi Prajwal,

I'm Kavya Menon. Like you, I studied at IIT Madras.

Clueso is building an AI platform that turns screen recordings into polished product videos and documentation. I also noticed this: Launched Clueso AI v2, an AI video editor with humans in control of creative decisions (Nov 2026). Recently I built PaperPal, a RAG chatbot over research papers with LangChain and an open LLM.

I'm looking for SDE internship roles and would love to help at Clueso. Would you be open to a 15-minute call, or could you point me to the right person?

Thanks,
Kavya Menon

Attempt 1 caught: subject: uses 'alumni', which the facts don't support

Attempt 2 caught: sentence 3 (why_them): uses 'impressive', which the facts don't support

## student → Maitreya Wagh (Bolna AI) · angle: stack
generator **ai** · attempts 2 · 5182 ms · 3010 tokens

**FastAPI and APIs at Bolna AI**

Hi Maitreya,

I am a B.Tech CSE student at IIT Madras. I work with FastAPI and see that Bolna AI focuses on APIs.

Bolna AI provides a voice‑AI agent platform that orchestrates speech recognition, LLMs and text‑to‑speech for phone calls at scale. I created PaperPal, a RAG chatbot built with FastAPI and Python to integrate LLM services.

Could we schedule a short call or could you direct me to the appropriate contact?

Thanks,
Kavya Menon

Attempt 1 caught: sentence 2 (common_ground): claims experience with 'matches ai's focus robust apis', which isn't in the sender's facts; sentence 4 (fit): claims experience with 'backends', which isn't in the sender's facts; sentence 5 (ask): '15' isn't in the facts it cites; subject: uses 'expertise', which the facts don't support

## student → Prateek Sachan (Bolna AI) · angle: stack
generator **ai** · attempts 1 · 9136 ms · 1514 tokens

**FastAPI experience and interest in Bolna AI internship**

Hi Prateek,

I am a B.Tech CSE student at IIT Madras. I noticed you focus on building robust APIs at Bolna AI, which aligns with my experience using FastAPI.

Bolna AI’s voice‑AI agent platform that orchestrates speech recognition, LLMs, and text‑to‑speech for phone calls at scale is exactly the kind of product I want to contribute to. I built PaperPal, a RAG chatbot over research papers with LangChain and an open LLM, using Python to integrate multiple services.

Would you be open to a short call or point me to the right person to discuss an SDE internship?

Thanks,
Kavya Menon

## student → Royal Jain (CodeParrot AI) · angle: stack
generator **template** · attempts 2 · 24676 ms · 3045 tokens · fallback: the AI draft failed the fact checks twice

**React engineer interested in CodeParrot AI**

Hi Royal,

I'm Kavya Menon, from IIT Madras. CodeParrot AI works with frontend, and React is one of the tools I use most.

CodeParrot AI is building an AI tool that helps developers build UI faster, generating frontend code. Recently I built PaperPal, a RAG chatbot over research papers with LangChain and an open LLM.

I'm looking for SDE internship roles and would love to help at CodeParrot AI. Would you be open to a 15-minute call, or could you point me to the right person?

Thanks,
Kavya Menon

Attempt 1 caught: sentence 2 (common_ground): claims experience with 'aligns ai's focus frontend development', which isn't in the sender's facts; sentence 5 (ask): '15' isn't in the facts it cites

Attempt 2 caught: subject: 'React' isn't in the facts it cites

## student → Vedant Agarwala (CodeParrot AI) · angle: stack
generator **ai** · attempts 1 · 9912 ms · 1426 tokens

**IIT Madras student interested in CodeParrot AI frontend work**

Hi Vedant,

I’m a B.Tech CSE student at IIT Madras. I noticed CodeParrot AI focuses on frontend tools, which aligns with my React experience.

Your AI product that generates UI code for developers is exactly the kind of devtools innovation I’m excited about. I built PaperPal, a full‑stack app using React on the frontend and FastAPI on the backend, giving me hands‑on experience delivering user‑focused interfaces.

Would you be open to a brief call to discuss potential SDE internship opportunities?

Thanks,
Kavya Menon

## student → Sujay Srivastava (Lab0) · angle: institution
generator **ai** · attempts 2 · 22312 ms · 2774 tokens

**IIT Madras student interested in Lab0 internship**

Hi Sujay,

I am a B.Tech CSE student at IIT Madras. I noticed we both share the IIT Madras background.

Lab0 builds an agent harness for ERP implementations in the AI SaaS space. I recently built PaperPal, a RAG chatbot for research papers using Python and LangChain, which aligns with your AI agent focus.

Would you have a few minutes for a quick call or could you point me to the right person?

Thanks,
Kavya Menon

Attempt 1 caught: sentence 5 (ask): '15' isn't in the facts it cites; subject: uses 'alum', which the facts don't support

## student → Harshit Vaishnav (OneFin) · angle: stack
generator **ai** · attempts 2 · 19039 ms · 2495 tokens

**FastAPI experience and OneFin APIs**

Hi Harshit,

I am a B.Tech CSE student at IIT Madras. I noticed OneFin focuses on APIs, which matches my skill with FastAPI.

Your platform is described as a Shopify for financial services, building devtools for fintech. I have used FastAPI to develop API endpoints in Python projects.

Would you be open to a brief call to discuss a possible SDE internship?

Thanks,
Kavya Menon

Attempt 1 caught: sentence 4 (fit): claims experience with 'several backend services', which isn't in the sender's facts

## student → Pratish Gandhi (OneFin) · angle: stack
generator **ai** · attempts 2 · 12766 ms · 2940 tokens

**IIT Madras student interested in OneFin APIs**

Hi Pratish,

I am a B.Tech CSE student at IIT Madras. I saw that OneFin’s work centers on APIs, which matches my experience with FastAPI.

Your platform is described as the Shopify for Financial Services, a key fintech devtool. My strongest backend skill is FastAPI, which I have applied using Python.

Could we schedule a short call or could you direct me to the appropriate person about an SDE internship?

Thanks,
Kavya Menon

Attempt 1 caught: sentence 4 (fit): claims experience with 'several backend services', which isn't in the sender's facts; subject: 'FastAPI' isn't in the facts it cites

## student → Arghya Bhattacharya (Adalat AI) · angle: domain
generator **ai** · attempts 2 · 3705 ms · 2927 tokens

**IIT Madras student interested in Adalat AI's LLM work**

Hi Arghya,

I am a B.Tech CSE student at IIT Madras. I built PaperPal, a RAG chatbot over research papers using LangChain and an open LLM, which aligns with Adalat AI’s focus on LLM technology.

Adalat AI offers an AI OS that transforms courts and accelerates justice. My experience with Python, FastAPI and building end‑to‑end LLM pipelines in PaperPal would let me contribute quickly.

Could we schedule a brief call to discuss potential SDE internship opportunities?

Thanks,
Kavya Menon

Attempt 1 caught: sentence 3 (why_them): claims the sender has been following the founder or company

## backend → Dipesh Mittal (DrDroid) · angle: employer
generator **ai** · attempts 2 · 2758 ms · 2816 tokens

**Former Shadowfax colleague interested in DrDroid backend role**

Hi Dipesh,

I am Arjun Shetty, a student of NIT Trichy. I noticed we both spent time at Shadowfax building backend services.

DrDroid’s AI assistant for production incidents in the devtools and observability domain is intriguing. My work on kube-cost, a Kubernetes cost dashboard using Go, Prometheus and OpenTelemetry, aligns with your focus on Kubernetes and AI agents.

Would you be open to a brief call or point me to the right person to discuss backend opportunities?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support

## backend → Siddarth Jain (DrDroid) · angle: employer
generator **ai** · attempts 2 · 3783 ms · 3192 tokens

**Former Shadowfax backend engineer interested in DrDroid**

Hi Siddarth,

I’m Arjun Shetty, a B.Tech from NIT Trichy. I noticed we both spent time at Shadowfax, where I was a backend engineer and you were a data scientist and chief of staff.

DrDroid’s AI assistant that surfaces production incidents from logs and Slack fits the devtools and observability domain. At Microsoft I have worked with Kubernetes, Go, and Prometheus, and I contributed to kube‑cost, a Kubernetes cost dashboard.

Would you be open to a brief call or point me to the right person to discuss backend opportunities?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support; sentence 4 (fit): claims experience with 'focused services', which isn't in the sender's facts

## backend → Pranay Prateek (SigNoz) · angle: employer
generator **ai** · attempts 2 · 11990 ms · 3035 tokens

**Former Microsoft colleague interested in SigNoz backend role**

Hi Pranay,

I’m Arjun Shetty, a Software Engineer at Microsoft. I noticed we both spent time at Microsoft, where you led product teams.

SigNoz’s open‑source observability platform built on OpenTelemetry matches my background. At Microsoft I’ve been working with Go, Kubernetes, and contributed to the kube‑cost dashboard that uses OpenTelemetry metrics with Grafana.

Would you be open to a brief call or point me to the right person to discuss backend opportunities?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 3 (why_them): claims an interest in 'devtools', which isn't in the sender's facts; sentence 4 (fit): claims experience with 'services', which isn't in the sender's facts

## backend → Khushboo Shrivastava (Coulomb AI) · angle: stack
generator **ai** · attempts 2 · 2643 ms · 2692 tokens

**Backend engineer with Prometheus experience for observability at Coulomb AI**

Hi Khushboo,

I am Arjun Shetty, I studied at NIT Trichy. My work with Prometheus aligns with Coulomb AI’s focus on observability.

I’m excited about your Battery Observability Platform for electric vehicles. I built kube-cost, a Kubernetes cost dashboard that uses OpenTelemetry and Prometheus, and I have strong Go and Kubernetes skills.

Could we schedule a brief call to discuss potential backend opportunities?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support

## backend → Santanu Mondal (Coulomb AI) · angle: stack
generator **template** · attempts 2 · 3374 ms · 2864 tokens · fallback: the AI draft failed the fact checks twice

**Prometheus engineer interested in Coulomb AI**

Hi Santanu,

I'm Arjun Shetty; most recently I worked at Shadowfax. Coulomb AI works with observability, and Prometheus is one of the tools I use most.

Coulomb AI is building a Battery Observability Platform for Electric Vehicles. Recently I built kube-cost, a Kubernetes cost dashboard with OpenTelemetry metrics and Grafana.

I'm looking for backend engineer roles and would love to help at Coulomb AI. Would you be open to a 15-minute call, or could you point me to the right person?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 1 (intro): uses 'graduated', which the facts don't support; sentence 2 (common_ground): uses 'extensively', which the facts don't support; sentence 3 (why_them): claims an interest in 'telemetry', which isn't in the sender's facts; sentence 4 (fit): claims experience with 'services', which isn't in the sender's facts

Attempt 2 caught: sentence 4 (fit): claims experience with 'code', which isn't in the sender's facts

## backend → Ankit Nayan (SigNoz) · angle: stack
generator **ai** · attempts 2 · 3914 ms · 3022 tokens

**Backend engineer with Prometheus experience interested in SigNoz**

Hi Ankit,

I am Arjun Shetty, a B.Tech from NIT Trichy. My work with Prometheus aligns closely with SigNoz’s focus on observability.

I admire how SigNoz provides an open‑source observability platform built on OpenTelemetry for logs, metrics, and traces. I contributed to kube‑cost, a Kubernetes cost dashboard using OpenTelemetry metrics, built with Go and Prometheus.

Would you be open to a brief call to discuss potential backend opportunities, or could you point me to the right contact?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support; sentence 4 (fit): 'Microsoft' isn't in the facts it cites; sentence 4 (fit): 'Shadowfax' isn't in the facts it cites; sentence 4 (fit): claims experience with 'services', which isn't in the sender's facts

## backend → Kushal Mohta (Optifye.ai) · angle: stack
generator **ai** · attempts 2 · 4475 ms · 2823 tokens

**Backend engineer with Prometheus experience for Optifye.ai**

Hi Kushal,

I am a backend engineer who studied at NIT Trichy. My work with Prometheus aligns with Optifye.ai’s focus on observability.

I see Optifye.ai building AI cameras for workforce monitoring within the observability domain. I recently contributed to kube‑cost, a Kubernetes cost dashboard that uses OpenTelemetry metrics and Prometheus.

Would you be open to a brief call or point me to the right person to discuss backend opportunities?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 1 (intro): uses 'graduated', which the facts don't support

## backend → Vivaan Baid (Optifye.ai) · angle: stack
generator **template** · attempts 2 · 2859 ms · 2862 tokens · fallback: the AI draft failed the fact checks twice

**Prometheus engineer interested in Optifye.ai**

Hi Vivaan,

I'm Arjun Shetty; most recently I worked at Shadowfax. Optifye.ai works with observability, and Prometheus is one of the tools I use most.

Optifye.ai is building AI cameras for workforce monitoring. Recently I built kube-cost, a Kubernetes cost dashboard with OpenTelemetry metrics and Grafana.

I'm looking for backend engineer roles and would love to help at Optifye.ai. Would you be open to a 15-minute call, or could you point me to the right person?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support; sentence 4 (fit): 'Microsoft' isn't in the facts it cites; sentence 4 (fit): 'Prometheus' isn't in the facts it cites; sentence 5 (ask): '15' isn't in the facts it cites; subject: uses 'expertise', which the facts don't support

Attempt 2 caught: sentence 4 (fit): 'Microsoft' isn't in the facts it cites; sentence 4 (fit): ties 'kube-cost' to Microsoft, which the sender's facts don't

## backend → Alagu M (Peoplebox.ai) · angle: institution
generator **ai** · attempts 2 · 2787 ms · 2718 tokens

**NIT Trichy connection and Peoplebox.ai backend interest**

Hi Alagu,

I am Arjun Shetty, and I studied at NIT Trichy. We both share the NIT Trichy background.

Peoplebox.ai offers an AI talent platform to hire, manage, and grow people. I built the kube-cost dashboard using Go, Kubernetes, and Prometheus, which matches the backend work at Peoplebox.ai.

Could we schedule a short call or could you direct me to the appropriate contact?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support; sentence 4 (fit): 'SaaS' isn't in the facts it cites; subject: uses 'alumni', which the facts don't support

## backend → Abhishek Choudhary (TrueFoundry) · angle: stack
generator **ai** · attempts 2 · 3354 ms · 3153 tokens

**Kubernetes work for TrueFoundry**

Hi Abhishek,

I’m Arjun Shetty, and I studied at NIT Trichy. I see TrueFoundry builds its AI platform on Kubernetes, which matches my Kubernetes experience.

Your enterprise AI platform delivers model serving and LLM deployment on customers’ own clouds via Kubernetes. I created kube-cost, a Kubernetes cost dashboard that uses OpenTelemetry metrics and Grafana.

Could we have a short call to explore fit, or could you direct me to the appropriate contact?

Thanks,
Arjun Shetty

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support; sentence 4 (fit): 'Microsoft' isn't in the facts it cites; sentence 4 (fit): ties 'the kube-cost dashboard' to Microsoft, which the sender's facts don't; subject: uses 'expertise', which the facts don't support

## generalist → Ankit Khandelwal (GroMo) · angle: institution
generator **ai** · attempts 2 · 13385 ms · 2727 tokens

**IIT Delhi connection and interest in GroMo**

Hi Ankit,

I’m Riya Kapoor, a B.Tech Mathematics and Computing student at IIT Delhi. I saw that we both studied at IIT Delhi.

GroMo’s app helps independent agents sell financial products in India. I built SplitUPI, a group‑expense app using React and TypeScript, giving me solid full‑stack experience.

Could we have a short call to discuss a full‑stack internship, or could you direct me to the appropriate person?

Thanks,
Riya Kapoor

Attempt 1 caught: subject: uses 'alum', which the facts don't support

## generalist → Rohit Taneja (Decentro) · angle: institution
generator **ai** · attempts 2 · 12091 ms · 2894 tokens

**IIT Delhi connection and Decentro internship**

Hi Rohit,

I am Riya Kapoor and I studied at IIT Delhi. We both share the IIT Delhi background, which makes me eager to connect.

Decentro offers an API platform for banking integrations, including KYC, payments, collections and lending. I built SplitUPI, a group expense app that settles debts with UPI payment links, giving me practical experience with payment flows.

Could we schedule a short call or could you direct me to the appropriate person about a full‑stack internship?

Thanks,
Riya Kapoor

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support; sentence 3 (why_them): claims an interest in 'fintech infrastructure', which isn't in the sender's facts; subject: uses 'alum', which the facts don't support

## generalist → Avijit Sharma (FrontPage) · angle: institution
generator **template** · attempts 2 · 3498 ms · 2610 tokens · fallback: the AI draft failed the fact checks twice

**Fellow IIT Delhi: full-stack internship at FrontPage?**

Hi Avijit,

I'm Riya Kapoor. Like you, I studied at IIT Delhi.

FrontPage is building a Community for 100M Indian Financial Market Traders & Investors. Recently I built SplitUPI, a group expense app that settles debts with UPI payment links.

I'm looking for full-stack internship roles and would love to help at FrontPage. Would you be open to a 15-minute call, or could you point me to the right person?

Thanks,
Riya Kapoor

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support; sentence 3 (why_them): claims an interest in 'fintech', which isn't in the sender's facts; subject: uses 'alum', which the facts don't support

Attempt 2 caught: sentence 3 (why_them): uses 'impressive', which the facts don't support

## generalist → Rajat Jaiswal (AlgoTest) · angle: institution
generator **ai** · attempts 2 · 2888 ms · 2659 tokens

**IIT Delhi connection and interest in AlgoTest**

Hi Rajat,

I am Riya Kapoor, from IIT Delhi. We both studied at IIT Delhi.

AlgoTest offers an ecosystem for options trading in India within the fintech sector. I built SplitUPI, a group‑expense app using React and TypeScript, giving me solid full‑stack experience.

Could we have a short call or could you direct me to the appropriate person for a full‑stack internship?

Thanks,
Riya Kapoor

Attempt 1 caught: sentence 1 (intro): uses 'graduate', which the facts don't support; subject: uses 'alumni', which the facts don't support

## generalist → Akash Sinha (Cashfree Payments) · angle: domain
generator **ai** · attempts 1 · 1527 ms · 1233 tokens

**SplitUPI and payments at Cashfree**

Hi Akash,

I am a B.Tech Mathematics and Computing student at IIT Delhi. I built SplitUPI, a group expense app that settles debts with UPI payment links, aligning with your focus on payments.

Cashfree provides payments, payouts and identity‑verification APIs for Indian businesses. My experience developing SplitUPI with React and TypeScript equips me to contribute to your full‑stack engineering efforts.

Could we schedule a brief call or could you point me to the right person for a full‑stack internship?

Thanks,
Riya Kapoor

## generalist → Harshil Mathur (Razorpay) · angle: domain
generator **ai** · attempts 1 · 1740 ms · 1252 tokens

**SplitUPI and Razorpay payments synergy**

Hi Harshil,

I am a B.Tech Mathematics and Computing student at IIT Delhi. I built SplitUPI, a group expense app that settles debts with UPI payment links, aligning with Razorpay’s focus on payments.

Razorpay is India’s only full‑stack financial solutions company for businesses. My experience building SplitUPI with React and TypeScript equips me to contribute to your payment platform.

Could we schedule a brief call or could you point me to the right person for a full‑stack internship?

Thanks,
Riya Kapoor

## generalist → Kush Taneja (FamPay) · angle: domain
generator **ai** · attempts 1 · 1602 ms · 1166 tokens

**Full‑stack internship inquiry – IIT Delhi student**

Hi Kush,

I am Riya Kapoor, a B.Tech Mathematics and Computing student at IIT Delhi. I built SplitUPI, a group expense app that settles debts via UPI payment links, aligning with your focus on payments.

FamPay’s mission as India’s first neobank for teenagers in the fintech space is inspiring. My experience with React and TypeScript equips me to contribute effectively to your full‑stack development needs.

Could we schedule a brief call to discuss potential internship opportunities or direct me to the appropriate contact?

Thanks,
Riya Kapoor

## generalist → Reeju Datta (Cashfree Payments) · angle: domain
generator **ai** · attempts 1 · 2144 ms · 1441 tokens

**Full‑stack internship inquiry – SplitUPI and payments**

Hi Reeju,

I am Riya Kapoor, a B.Tech Mathematics and Computing student at IIT Delhi. I built SplitUPI, a group expense app that settles debts with UPI payment links, aligning with Cashfree’s focus on payments.

Cashfree provides payments, payouts and identity‑verification APIs for Indian businesses, which excites me about its fintech impact. My experience with React and TypeScript equips me to contribute to full‑stack development at Cashfree.

Could we schedule a brief call to discuss potential internship opportunities, or could you point me to the appropriate contact?

Thanks,
Riya Kapoor

## generalist → Sambhav Jain (FamPay) · angle: domain
generator **ai** · attempts 1 · 1618 ms · 1198 tokens

**SplitUPI and payments at FamPay**

Hi Sambhav,

I am a B.Tech Mathematics and Computing student at IIT Delhi. I built SplitUPI, a group expense app that settles debts with UPI payment links, aligning with your focus on payments.

FamPay’s mission as India’s first neobank for teenagers caught my attention. My experience with React and TypeScript would let me contribute quickly to your full‑stack team.

Would you be open to a brief call or point me to the right person to discuss a full‑stack internship?

Thanks,
Riya Kapoor

## generalist → Shashank Kumar (Razorpay) · angle: domain
generator **ai** · attempts 1 · 1467 ms · 1135 tokens

**Full‑stack internship inquiry – IIT Delhi student**

Hi Shashank,

I am Riya Kapoor, a B.Tech Mathematics and Computing student at IIT Delhi. I built SplitUPI, a group expense app that settles debts with UPI payment links, which aligns with Razorpay’s focus on payments.

Razorpay’s full‑stack financial solutions for businesses in the fintech space are exactly the kind of impact I want to contribute to. My experience with React and TypeScript equips me to work on end‑to‑end web products efficiently.

Could we schedule a brief call or could you point me to the right person to discuss a full‑stack internship?

Thanks,
Riya Kapoor

