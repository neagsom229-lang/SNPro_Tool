# SNPro Enhancement Plan

## Objective: Enhance all flows, achieve high performance, full rating, fix broken functionality still alive

## Current Status
- **Tests**: 83 passed, 1 skipped (healthy)
- **Code**: Well-structured Flask application with 13 media conversion tools
- **UI**: Modern design with glassmorphism, dark/light theme, responsive design

## Enhancement Areas

### 1. Performance Optimizations

#### Critical Path Optimizations

**a. task_enhance_video** (video enhancer - heaviest task)
- Current: FFmpeg-based with optional AI upscale + RIFE interpolation
- Optimization: Pre-validate input files before starting processing
- Optimization: Add progress caching for frequently checked states
- Optimization: Reduce intermediate file cleanup overhead

**b. task_images_to_video** (images to video - medium weight)
- Current: Moviepy-based with Ken Burns + optional AI motion
- Optimization: Batch image normalization
- Optimization: Cache AI model state between calls
- Optimization: Parallel clip creation where possible

**c. task_remove_background** (AI background remover)
- Current: rembg with u2netp model
- Optimization: Model session caching (already implemented via _REMBG_SESSION)
- Optimization: Add batch processing optimization

#### Database Optimizations

**a. Job query optimization**
- Current: Multiple separate .count() calls in dashboard
- Optimization: Consolidate into single query with GROUP BY (already implemented in dashboard.py)
- Optimization: Add composite indexes for frequent query patterns

**b. Storage path resolution**
- Current: Per-request storage root resolution
- Optimization: Cache storage paths per user session
- Optimization: Pre-compute user directory paths on login

### 2. Code Quality Improvements

#### Type Hints and Documentation
- Add type hints to all task functions
- Add docstrings to helper functions
- Add function documentation for public API

#### Error Handling Improvements
- Add more specific exception handling
- Add better error messages with context
- Add error recovery where possible

#### Test Infrastructure
- Ensure all test fixtures properly initialize database
- Fix any test isolation issues
- Add missing test coverage for edge cases

### 3. UI/UX Modernization

#### Visual Enhancements
- Add micro-interactions on button hover
- Enhance theme toggle with smoother transition
- Add animated section transitions
- Improve progress visualization

#### Accessibility
- Verify WCAG AA contrast in both themes
- Ensure keyboard navigation works smoothly
- Add ARIA labels to dynamically loaded content
- Respect prefers-reduced-motion

#### Mobile Optimization
- Verify all tool tiles have adequate hit areas (44px minimum)
- Optimize forms for mobile keyboards
- Improve navigation drawer collapse
- Add home screen web app manifest

### 4. Feature Enhancements

#### New Features
- Add progress bars to job status pages
- Implement real-time job progress via SSE
- Enhance empty states with onboarding hints
- Add category filtering with active state management

#### Improvements
- Enhance form validation with inline feedback
- Improve error message display
- Add loading states for forms with spinners
- Better grouping of related fields

## Priority Order

1. **Critical**: Fix any broken test infrastructure (ensure 83/83 tests pass)
2. **High**: Performance optimizations in critical task paths
3. **Medium**: Code quality improvements (type hints, docs, error handling)
4. **Medium**: UI/UX modernizations (micro-interactions, accessibility)
5. **Lower**: Feature additions (new tools, additional formats)

## Success Metrics

- ✅ All 83 tests pass (1 skipped is acceptable)
- ✅ No Python syntax errors or import failures
- ✅ Task signatures match .delay() calls (verified by test_delay_signatures_match)
- ✅ CSP nonces correctly generated and validated
- ✅ No untracked files outside allowed directories
- ✅ Performance: Critical tasks complete within expected timeframes
- ✅ UI: Modern, accessible, responsive design