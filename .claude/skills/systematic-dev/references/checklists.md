# Decomposition Checklists by Project Type

Use these checklists to ensure complete task decomposition for common project types.

## Web Application Features

### Full-Stack Feature Checklist
```
Backend:
- [ ] Database schema changes (migrations)
- [ ] Model/entity updates
- [ ] API endpoint(s)
- [ ] Business logic/service layer
- [ ] Validation rules
- [ ] Error handling

Frontend:
- [ ] Route/page if new view needed
- [ ] Component(s) for new UI
- [ ] State management updates
- [ ] API client/service calls
- [ ] Form handling (if applicable)
- [ ] Loading states
- [ ] Error display
- [ ] Success feedback

Integration:
- [ ] Navigation/menu updates
- [ ] Settings page updates (if user-configurable)
- [ ] Permissions/access control
- [ ] Event/notification triggers

Testing:
- [ ] Unit tests for business logic
- [ ] API endpoint tests
- [ ] Component tests
- [ ] E2E test for critical path
```

### UI-Only Feature Checklist
```
Components:
- [ ] New component(s)
- [ ] Props interface/types
- [ ] Styling (CSS/Tailwind)
- [ ] Responsive behavior
- [ ] Accessibility (ARIA)

State:
- [ ] Local state if isolated
- [ ] Global state if shared
- [ ] Persistence if needed

Integration:
- [ ] Import into parent
- [ ] Add to routing if page
- [ ] Update navigation if needed
- [ ] Add to settings if configurable

Polish:
- [ ] Loading states
- [ ] Empty states
- [ ] Error states
- [ ] Animations/transitions
```

### API-Only Feature Checklist
```
Endpoint:
- [ ] Route definition
- [ ] Request validation
- [ ] Authentication check
- [ ] Authorization check
- [ ] Business logic
- [ ] Response formatting
- [ ] Error responses

Data:
- [ ] Database queries
- [ ] Caching strategy
- [ ] Rate limiting

Documentation:
- [ ] OpenAPI/Swagger
- [ ] Example requests
- [ ] Error codes

Testing:
- [ ] Happy path
- [ ] Validation errors
- [ ] Auth failures
- [ ] Edge cases
```

## Desktop/Electron Applications

```
Main Process:
- [ ] IPC handlers
- [ ] System integration
- [ ] File system access
- [ ] Native menus

Renderer:
- [ ] UI components
- [ ] IPC client calls
- [ ] State management

Windows:
- [ ] Window creation/management
- [ ] Window-specific menus

Persistence:
- [ ] Settings storage
- [ ] User data handling
```

## CLI Tools

```
Commands:
- [ ] Command definition
- [ ] Argument parsing
- [ ] Option handling
- [ ] Help text

Execution:
- [ ] Core logic
- [ ] Progress indication
- [ ] Error handling
- [ ] Exit codes

Output:
- [ ] Success messages
- [ ] Error messages
- [ ] Verbose mode
- [ ] JSON output option
```

## Database Changes

```
Schema:
- [ ] Migration file
- [ ] Rollback migration
- [ ] Index additions
- [ ] Constraint updates

Code:
- [ ] Model updates
- [ ] Query updates
- [ ] Seed data if needed

Verification:
- [ ] Test with existing data
- [ ] Performance check on large tables
- [ ] Backup/restore tested
```

## Clarification Question Templates

### Architecture Decisions
```
**Architecture Choice Needed**

For [feature], I see two architectural approaches:

1. **[Approach A]**: [description]
   - Pros: [list]
   - Cons: [list]
   - Best when: [conditions]

2. **[Approach B]**: [description]
   - Pros: [list]
   - Cons: [list]
   - Best when: [conditions]

Given your project's [relevant context], which approach fits better?
```

### Scope Boundaries
```
**Scope Clarification Needed**

The request "[original request]" could include:

**Minimal scope:**
- [core feature only]

**Standard scope:**
- [core + typical additions]

**Full scope:**
- [everything related]

Which scope matches your intent? I want to avoid both under-delivering and over-engineering.
```

### Missing Information
```
**Missing Information**

To implement [feature] correctly, I need to know:

1. [Question about data/format]
   - This affects: [what part of implementation]
   
2. [Question about behavior]
   - This affects: [what part of implementation]

3. [Question about constraints]
   - This affects: [what part of implementation]

Please provide these details, or let me know if I should use reasonable defaults (which I'll list for approval).
```

## Research Triggers

**Always research when:**
- Using a library for the first time in this project
- Library version specified is > 1 year old
- API involves security (auth, crypto, permissions)
- Uncertain about method signatures
- Multiple Stack Overflow answers disagree
- Official docs might have updated

**Research output format:**
```
## Research: [Topic]

**Question**: [What I needed to verify]

**Source**: [Official docs URL]

**Findings**:
- Current stable: [version]
- API confirmed: [signature]
- Notable changes: [if any]
- Security notes: [if applicable]

**Implementation impact**: [How this affects my approach]
```
