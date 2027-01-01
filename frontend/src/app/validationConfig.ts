import { z } from 'zod'

// Zod otherwise probes whether it may generate code, which the production security policy blocks.
// Import this before anything that builds a schema.
z.config({ jitless: true })
