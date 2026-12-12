# 🌊 Flood Watch: AI-Driven Flood Risk Monitoring & Early Warning System

**Live hydrological risk monitoring and automated early-warning alerts for Malawi's pilot catchments.**

[![Daily Risk Refresh & Alerts](https://github.com/leisuperhuman/floodwatch/actions/workflows/daily_refresh.yml/badge.svg)](https://github.com/leisuperhuman/floodwatch/actions/workflows/daily_refresh.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 📖 About the Project
Flash floods and waterlogging devastate smallholder farmers in Malawi annually. While global weather APIs provide raw data, this data is often inaccessible, overly complex, or throttled when accessed directly by local applications. 

**Flood Watch** bridges this gap. It is an end-to-end, autonomous data pipeline that ingests raw meteorological data, computes localized flood-risk scores, and delivers actionable, bilingual (English/Chichewa) safety advice to Agricultural Extension Development Officers (AEDOs) and farmers via web dashboards and automated SMS alerts.

## 🏗️ System Architecture

```mermaid
graph TD
    A[Open-Meteo Weather API] -->|Daily Fetch| B(GitHub Actions Scheduler)
    B -->|Compute Risk Score| C[(Neon PostgreSQL DB)]
    C -->|Read Live Data| D[FastAPI on Render]
    D -->|JSON API| E[Streamlit AEDO Dashboard]
    D -->|JSON API| F[Streamlit Public App]
    C -->|Check High Risk| G[Python SMS Script]
    G -->|Trigger Alert| H[Africa's Talking API]
    H -->|SMS| I[Farmers' Phones]