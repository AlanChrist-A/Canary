# Product

<!-- impeccable:product-schema 1 -->

Facts below come from the README, ADRs and result files. Lines marked (assumed) were not confirmed by the owner.

## Platform

web

## Stack

Static HTML, CSS and JavaScript on Cloudflare, no framework, no build step (delegated by the owner on 2026-12-22, who asked for a fast first load).

## Users

- Recruiters and hiring managers for data and risk roles, reading a portfolio link on a laptop or phone for a minute or two (assumed).
- Interviewers who know VaR and want to check whether the testing was honest (assumed).
- The owner, showing the project in an interview or a two-minute video.

## Purpose

Canary forecasts how much a paper ₹100 crore fund could lose on its next trading day, commits the forecast publicly before the outcome exists, and keeps score of how often it was wrong.

## What makes it different

The questions and pass rules were written before any result. The last two years were locked and opened once. A failed idea (machine learning) is reported as failed. Missed days stay missing.

## Must preserve

- Every number comes from a committed result file. No invented claims.
- No raw market price is published.
- It is a paper fund and an educational project, not investment advice.
- Public results: today's forecast, live track record, stress sliders, Crisis Replay, Q1, Q2, Q3, final verdict, known limits.
- Plain English. Terms such as VaR are explained where they first appear.

## Accessibility

Keyboard use, visible focus, reduced motion, readable contrast, phone width 360 px and up. Colour is never the only signal.
