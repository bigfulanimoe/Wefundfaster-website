# WeFundFaster

## Overview

WeFundFaster is a mobile-first landing page and lead generation platform for real estate investors seeking funding. The application provides a streamlined multi-step form flow where users select their funding type (Buy, Refinance, Cash Out) and asset type, capturing leads for follow-up by capital specialists.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Framework**: React 18 with TypeScript
- **Routing**: Wouter (lightweight React router)
- **State Management**: TanStack React Query for server state, React useState for local state
- **Styling**: Tailwind CSS with shadcn/ui component library
- **Animations**: Framer Motion for smooth transitions between form steps
- **Build Tool**: Vite with React plugin

### Backend Architecture
- **Runtime**: Node.js with Express 5
- **Language**: TypeScript (ESM modules)
- **API Pattern**: RESTful endpoints defined in shared routes file with Zod validation
- **Development**: Hot module replacement via Vite middleware in dev mode

### Data Layer
- **ORM**: Drizzle ORM with PostgreSQL dialect
- **Schema**: Defined in `shared/schema.ts` with Zod integration via drizzle-zod
- **Migrations**: Managed via drizzle-kit with migrations output to `/migrations`

### Project Structure
- `/client` - React frontend application
- `/server` - Express backend API
- `/shared` - Shared types, schemas, and route definitions
- `/script` - Build scripts (`npm run build` runs `script/build.ts`)
- `netlify.toml` - Netlify builds the front end and publishes `dist/public`

### Key Design Patterns
- **Shared Schema**: Database schema and API routes are defined in `/shared` for type safety across frontend and backend
- **API Contract**: Routes defined with Zod schemas for input validation and response typing
- **Component Architecture**: shadcn/ui components in `/client/src/components/ui`, custom components alongside pages

## External Dependencies

### Database
- **PostgreSQL**: Primary database accessed via `DATABASE_URL` environment variable
- **Connection**: Uses `pg` Pool with Drizzle ORM wrapper

### UI Component Library
- **shadcn/ui**: Pre-built accessible components using Radix UI primitives
- **Configuration**: `components.json` defines component paths and Tailwind settings

### Fonts
- Google Fonts: Outfit (display), Inter (body), DM Sans

### Email Integration
- **Outlook**: Connected via Replit Outlook connector for sending lead notification emails
- **Endpoint**: POST `/api/submit-deal` sends formatted HTML email to acquisitions@wefundfaster.com
- **Email Format**: Professional one-page summary with contact info, deal details, and timestamp
- **Implementation**: `server/outlook.ts` handles Microsoft Graph API authentication and email sending

### SEO & AEO Optimization
- **Per-Page SEO**: Each loan page uses react-helmet-async for unique titles, meta descriptions, canonical URLs, and Open Graph tags
- **Structured Data**: index.html contains Organization, WebSite, and Service JSON-LD schemas
- **FAQPage Schema**: Both homepage FundingAnswers component and individual loan pages include FAQPage JSON-LD
- **Homepage FAQ Topics**: DSCR Loans, Bridge Loans, Fix & Flip Loans, Refinance Loans (14 questions total)
- **Loan Pages**: Each includes Quick Answer block, Typical Requirements list, 8 FAQs, contact block, and CTAs

### Business Contact Information
- **Email**: acquisitions@wefundfaster.com
- **Phone**: 816-610-8175
- **Website**: https://wefundfaster.com

### Environment Variables Required
- `DATABASE_URL`: PostgreSQL connection string (required for database operations)
- Outlook integration is managed via Replit Connectors (connection:conn_outlook_01KGAF8EBFJ93JT3RT8TD3ADK8)