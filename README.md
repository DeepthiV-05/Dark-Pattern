# Dark-Pattern
# AI-Powered Browser Extension for Dark Pattern Detection in E-commerce Websites

## Overview

Dark patterns are deceptive user interface (UI) designs intentionally created to manipulate users into making decisions they might not otherwise choose, such as purchasing unnecessary products, subscribing to unwanted services, or sharing personal information. These manipulative techniques negatively affect user trust, online privacy, and consumer rights.

This project aims to develop an AI-powered browser extension capable of detecting dark patterns on e-commerce websites in real time. The extension analyzes webpage content using Natural Language Processing (NLP), lightweight Machine Learning models, and Explainable Artificial Intelligence (XAI) to identify deceptive language and interface elements. When a dark pattern is detected, the extension provides users with a warning along with an explanation of why the content is considered manipulative.

---

## Problem Statement

Many online shopping platforms employ deceptive design strategies that influence user decisions without their awareness. Existing browser extensions primarily rely on manually defined rules and cannot effectively detect newly emerging or context-dependent dark patterns. There is a need for an intelligent, explainable, and lightweight system capable of automatically identifying such patterns while preserving user privacy through local processing.

---

## Project Objectives

- Detect textual dark patterns on e-commerce websites using NLP techniques.
- Identify deceptive interface elements through DOM analysis.
- Classify detected dark patterns into predefined categories.
- Provide real-time alerts while users browse online shopping websites.
- Explain why a particular interface element has been flagged using Explainable AI.
- Ensure lightweight inference suitable for browser execution.

---

## Scope

The project focuses on browser-based detection of dark patterns commonly found on e-commerce platforms. The system analyzes webpage text and Document Object Model (DOM) elements to detect manipulative content without collecting personal user data.

---

## Proposed Solution

The proposed system consists of the following modules:

1. Browser Extension
2. Webpage Content Extraction
3. DOM Parser
4. Text Preprocessing
5. NLP-Based Dark Pattern Detection
6. Machine Learning Classification
7. Explainable AI Module
8. User Warning Interface

---

## Methodology

1. Collect webpage content from e-commerce websites.
2. Extract textual information and relevant DOM elements.
3. Clean and preprocess the extracted text.
4. Convert text into machine-understandable embeddings.
5. Detect dark patterns using lightweight NLP models.
6. Classify the detected pattern.
7. Generate explanations using Explainable AI.
8. Display warnings through the browser extension.

---

## Technologies

- Python
- JavaScript
- HTML
- CSS
- FastAPI
- Hugging Face Transformers
- DistilBERT / MiniLM
- ONNX Runtime
- Chrome Extension API
- Git
- GitHub

---

## Expected Outcomes

- AI-powered browser extension
- Automatic dark pattern detection
- Explainable warnings
- Lightweight local inference
- Improved consumer awareness
- Research publication potential

---

## Future Enhancements

- Visual dark pattern detection using Computer Vision.
- Support for multilingual websites.
- Mobile browser compatibility.
- Personalized risk assessment.
- Continuous learning from newly discovered dark patterns.

---

## Repository Structure
DarkPatternExposer/
│
├── docs/
├── dataset/
├── models/
├── extension/
├── backend/
├── notebooks/
├── results/
├── README.md
└── requirements.txt


---

## Current Status

- [x] Research topic finalized
- [ ] Literature survey
- [ ] Dataset collection
- [ ] System design
- [ ] Model development
- [ ] Browser extension development
- [ ] Testing
- [ ] Documentation

---

## Authors

Mohana Priya M, Deepthi V, Harisha F

M.Tech Artificial Intelligence

Research Project (2026)
