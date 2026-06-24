# TypeScript Engineering Specification

**Version:** 1.0.0
**Status:** Active
**Parent Spec:** [DUTCHSPEC.md](./DUTCHSPEC.md)
**Owner:** Software Engineering
**Last Updated:** 2026-01-21

---

## 1. Purpose

This specification defines TypeScript-specific engineering standards for Dutch Bros projects. It supplements the core [Dutch Engineering Spec](./DUTCHSPEC.md) with TypeScript tooling, Vue/Nuxt patterns, and frontend best practices.

**Applies to:** All TypeScript projects including Nuxt, Vue, Astro, SvelteKit, and Node.js applications.

---

## 2. Tooling Requirements

| ID | Requirement | Level | Tool |
|----|-------------|-------|------|
| TS-TOOL-001 | Projects MUST use pnpm for package management | MUST | [pnpm](https://pnpm.io/) |
| TS-TOOL-002 | Projects MUST use TypeScript in strict mode | MUST | [typescript](https://www.typescriptlang.org/) |
| TS-TOOL-003 | Projects MUST use ESLint with @antfu/eslint-config | MUST | [eslint](https://eslint.org/) |
| TS-TOOL-004 | Projects MUST use Vitest for testing | MUST | [vitest](https://vitest.dev/) |
| TS-TOOL-005 | Projects SHOULD target ES2022+ | SHOULD | - |
| TS-TOOL-006 | Projects SHOULD use Zod for runtime validation | SHOULD | [zod](https://zod.dev/) |

### 2.1 pnpm Configuration

```bash
# Initialize new project
pnpm create nuxt my-project
cd my-project

# Add dependencies
pnpm add zod @vueuse/core

# Add dev dependencies
pnpm add -D vitest @vue/test-utils happy-dom

# Run commands
pnpm dev
pnpm test
pnpm lint
```

### 2.2 package.json Scripts

```json
{
  "scripts": {
    "dev": "nuxt dev",
    "build": "nuxt build",
    "preview": "nuxt preview",
    "lint": "eslint .",
    "lint:fix": "eslint . --fix",
    "test": "vitest",
    "test:coverage": "vitest --coverage",
    "typecheck": "nuxt typecheck"
  }
}
```

---

## 3. TypeScript Configuration

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TS-CFG-001 | `strict` mode MUST be enabled | MUST | Type safety |
| TS-CFG-002 | `noUncheckedIndexedAccess` SHOULD be enabled | SHOULD | Array safety |
| TS-CFG-003 | `noImplicitReturns` MUST be enabled | MUST | Explicit returns |
| TS-CFG-004 | Path aliases SHOULD be configured | SHOULD | Clean imports |

### 3.1 tsconfig.json

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "noImplicitReturns": true,
    "noFallthroughCasesInSwitch": true,
    "skipLibCheck": true,
    "paths": {
      "~/*": ["./src/*"],
      "@/*": ["./src/*"]
    }
  }
}
```

---

## 4. Code Style Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TS-STYLE-001 | Prefer `interface` over `type` for object shapes | MUST | Extensibility |
| TS-STYLE-002 | Avoid `any` - use `unknown` when type is uncertain | MUST | Type safety |
| TS-STYLE-003 | Use `const` assertions for literal types | SHOULD | Narrowing |
| TS-STYLE-004 | Prefer named exports over default exports | SHOULD | Refactoring |
| TS-STYLE-005 | Use `satisfies` for type checking without widening | SHOULD | Precision |

### 4.1 Type Definitions

```typescript
// Good - interface for objects
interface Customer {
  id: number
  email: string
  name: string
  createdAt: Date
}

// Good - type for unions/intersections
type OrderStatus = 'pending' | 'processing' | 'completed' | 'cancelled'

// Good - const assertion
const ORDER_STATUSES = ['pending', 'processing', 'completed', 'cancelled'] as const
type OrderStatus = typeof ORDER_STATUSES[number]

// Bad - avoid any
function processData(data: any) { } // Don't do this

// Good - use unknown and narrow
function processData(data: unknown) {
  if (isCustomer(data)) {
    // data is now Customer
  }
}
```

### 4.2 Type Guards

```typescript
// Type guard function
function isCustomer(value: unknown): value is Customer {
  return (
    typeof value === 'object' &&
    value !== null &&
    'id' in value &&
    'email' in value
  )
}

// With Zod (preferred)
import { z } from 'zod'

const CustomerSchema = z.object({
  id: z.number(),
  email: z.string().email(),
  name: z.string().min(1),
})

type Customer = z.infer<typeof CustomerSchema>

// Validates and types in one step
const customer = CustomerSchema.parse(unknownData)
```

---

## 5. Runtime Validation

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TS-VAL-001 | External data MUST be validated at runtime | MUST | Security |
| TS-VAL-002 | API responses SHOULD be validated with Zod | SHOULD | Type safety |
| TS-VAL-003 | Form inputs MUST be validated before submission | MUST | UX |
| TS-VAL-004 | Environment variables SHOULD be validated at startup | SHOULD | Fail fast |

### 5.1 Zod Schemas

```typescript
import { z } from 'zod'

// API response validation
const ApiResponseSchema = z.object({
  data: z.array(CustomerSchema),
  meta: z.object({
    total: z.number(),
    page: z.number(),
    pageSize: z.number(),
  }),
})

// Environment validation
const EnvSchema = z.object({
  NUXT_PUBLIC_API_URL: z.string().url(),
  DATABASE_URL: z.string(),
  NODE_ENV: z.enum(['development', 'production', 'test']),
})

// Validate at startup
const env = EnvSchema.parse(process.env)
```

---

## 6. Framework-Specific Requirements

### 6.1 Nuxt 3

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TS-NUXT-001 | Use `<script setup lang="ts">` syntax | MUST | Composition API |
| TS-NUXT-002 | Use auto-imports (no manual imports for Vue/Nuxt) | MUST | DX |
| TS-NUXT-003 | Use `useFetch`/`useAsyncData` for data fetching | MUST | SSR support |
| TS-NUXT-004 | Composables MUST be in `composables/` directory | MUST | Auto-import |
| TS-NUXT-005 | Server routes MUST be in `server/api/` | MUST | Convention |

```vue
<script setup lang="ts">
// No imports needed - auto-imported
const route = useRoute()
const { data: customers } = await useFetch('/api/customers')

// Typed props
const props = defineProps<{
  customerId: number
  showDetails?: boolean
}>()

// Typed emits
const emit = defineEmits<{
  select: [customer: Customer]
  close: []
}>()
</script>

<template>
  <div>
    <CustomerCard
      v-for="customer in customers"
      :key="customer.id"
      :customer="customer"
      @select="emit('select', $event)"
    />
  </div>
</template>
```

### 6.2 Vue 3 Composables

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TS-VUE-001 | Composables MUST start with `use` prefix | MUST | Convention |
| TS-VUE-002 | Composables MUST return typed objects | MUST | Type safety |
| TS-VUE-003 | Use VueUse utilities when available | SHOULD | Avoid reinventing |

```typescript
// composables/useCustomers.ts
export function useCustomers() {
  const customers = ref<Customer[]>([])
  const loading = ref(false)
  const error = ref<Error | null>(null)

  async function fetchCustomers() {
    loading.value = true
    error.value = null
    try {
      const response = await $fetch('/api/customers')
      customers.value = CustomerSchema.array().parse(response)
    }
    catch (e) {
      error.value = e instanceof Error ? e : new Error('Unknown error')
    }
    finally {
      loading.value = false
    }
  }

  return {
    customers: readonly(customers),
    loading: readonly(loading),
    error: readonly(error),
    fetchCustomers,
  }
}
```

### 6.3 Astro

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TS-ASTRO-001 | Use `.astro` components for static content | MUST | Performance |
| TS-ASTRO-002 | Use client directives sparingly | SHOULD | Bundle size |
| TS-ASTRO-003 | Prefer content collections for markdown | SHOULD | Type safety |

### 6.4 SvelteKit

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TS-SVELTE-001 | Use `$props()` rune for typed props | MUST | Svelte 5 |
| TS-SVELTE-002 | Use load functions for data fetching | MUST | SSR support |
| TS-SVELTE-003 | Actions SHOULD be typed with `Action` generic | SHOULD | Type safety |

---

## 7. Testing Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TS-TEST-001 | Tests MUST use Vitest | MUST | Standard tooling |
| TS-TEST-002 | Component tests MUST use @vue/test-utils | MUST | Vue testing |
| TS-TEST-003 | Tests SHOULD use happy-dom for DOM | SHOULD | Performance |
| TS-TEST-004 | API mocking SHOULD use MSW | SHOULD | Realistic mocks |

### 7.1 Vitest Configuration

```typescript
// vitest.config.ts
import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  test: {
    environment: 'happy-dom',
    coverage: {
      provider: 'v8',
      reporter: ['text', 'json', 'html'],
      thresholds: {
        lines: 80,
        branches: 80,
        functions: 80,
      },
    },
  },
})
```

### 7.2 Component Testing

```typescript
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import CustomerCard from '~/components/CustomerCard.vue'

describe('CustomerCard', () => {
  const mockCustomer: Customer = {
    id: 1,
    email: 'test@example.com',
    name: 'Test User',
    createdAt: new Date(),
  }

  it('renders customer name', () => {
    const wrapper = mount(CustomerCard, {
      props: { customer: mockCustomer },
    })
    expect(wrapper.text()).toContain('Test User')
  })

  it('emits select event on click', async () => {
    const wrapper = mount(CustomerCard, {
      props: { customer: mockCustomer },
    })
    await wrapper.trigger('click')
    expect(wrapper.emitted('select')).toHaveLength(1)
  })
})
```

---

## 8. ESLint Configuration

```javascript
// eslint.config.js
import antfu from '@antfu/eslint-config'

export default antfu({
  vue: true,
  typescript: true,
  rules: {
    'no-console': 'warn',
    'vue/block-order': ['error', { order: ['script', 'template', 'style'] }],
  },
})
```

---

## 9. Project Structure

### 9.1 Nuxt Project

```
my-nuxt-app/
├── assets/              # Uncompiled assets (SCSS, images)
├── components/          # Auto-imported Vue components
│   ├── ui/              # Generic UI components
│   └── domain/          # Business domain components
├── composables/         # Auto-imported composables
├── layouts/             # Page layouts
├── middleware/          # Route middleware
├── pages/               # File-based routing
├── plugins/             # Nuxt plugins
├── public/              # Static files
├── server/
│   ├── api/             # API routes
│   ├── middleware/      # Server middleware
│   └── utils/           # Server utilities
├── stores/              # Pinia stores
├── types/               # TypeScript types
├── utils/               # Auto-imported utilities
├── nuxt.config.ts
├── package.json
└── tsconfig.json
```

### 9.2 Generic TypeScript Project

```
my-ts-project/
├── src/
│   ├── index.ts
│   ├── types/
│   ├── utils/
│   └── services/
├── tests/
│   ├── unit/
│   └── integration/
├── package.json
├── tsconfig.json
└── vitest.config.ts
```

---

## 10. Error Handling

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| TS-ERR-001 | Use custom error classes | MUST | Specificity |
| TS-ERR-002 | Handle errors at component boundaries | MUST | UX |
| TS-ERR-003 | Use Result types for recoverable errors | SHOULD | Explicit handling |

### 10.1 Error Classes

```typescript
export class AppError extends Error {
  constructor(
    message: string,
    public code: string = 'INTERNAL_ERROR',
    public statusCode: number = 500,
  ) {
    super(message)
    this.name = 'AppError'
  }
}

export class ValidationError extends AppError {
  constructor(message: string, public field?: string) {
    super(message, 'VALIDATION_ERROR', 400)
    this.name = 'ValidationError'
  }
}

export class NotFoundError extends AppError {
  constructor(resource: string, id: string | number) {
    super(`${resource} not found: ${id}`, 'NOT_FOUND', 404)
    this.name = 'NotFoundError'
  }
}
```

---

## Appendix A: Recommended Packages

| Category | Package | Purpose |
|----------|---------|---------|
| Validation | zod | Runtime type validation |
| Utilities | @vueuse/core | Vue composition utilities |
| State | pinia | State management |
| Forms | vee-validate | Form validation |
| HTTP | ofetch | Fetch wrapper |
| Date | date-fns | Date manipulation |
| Icons | @iconify/vue | Icon system |

---

## Appendix B: Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-01-21 | Initial release |
