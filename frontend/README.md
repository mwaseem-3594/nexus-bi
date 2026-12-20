# Nexus BI - Frontend

The frontend application for the Nexus BI Business Intelligence and Decision Intelligence platform.

It provides dataset management, authentication, analytics dashboards, and business reports.

## Technology Stack

- Next.js 16
- React 19
- TypeScript
- Tailwind CSS
- Recharts
- Lucide React

## Requirements

- Node.js (LTS recommended)
- npm
- Nexus BI FastAPI backend

## Installation

Run npm install from the frontend directory.

## Environment Configuration

Create .env.local with:

NEXT_PUBLIC_API_URL=http://localhost:8000

Do not commit .env.local or files containing secrets.

## Development

Run npm run dev and open http://localhost:3000.

## Quality Checks

- npm run lint
- npm run build

## Production

Run npm run start after building.

## Backend Integration

The frontend communicates with the Nexus BI FastAPI backend using NEXT_PUBLIC_API_URL.
