import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { EmptyState, ErrorState, SkeletonBlock, StatusBadge } from '../components/GlassUI';
import { BrandLogo } from '../components/BrandLogo';
import { ThemeProvider } from '../contexts/ThemeContext';
import { ToastProvider } from '../contexts/ToastContext';
import { LoginPage } from '../pages/PublicPages';

// Mock fetch for LoginPage demo-info query
vi.stubGlobal(
  'fetch',
  vi.fn(() =>
    Promise.resolve({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ demo_enabled: false }),
    })
  )
);

vi.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({
    user: null,
    loading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
    hasRole: () => false,
  }),
}));

describe('FindBack AI Frontend Components', () => {
  it('renders BrandLogo wordmark and SVG', () => {
    render(<BrandLogo />);
    expect(screen.getByText(/FindBack/i)).toBeInTheDocument();
  });

  it('renders EmptyState, ErrorState, SkeletonBlock, and StatusBadge properly', () => {
    const retry = vi.fn();
    render(
      <div>
        <SkeletonBlock />
        <EmptyState title="No items" description="Nothing found yet" />
        <ErrorState message="Network timeout" onRetry={retry} />
        <StatusBadge status="strong_candidate" />
      </div>
    );
    expect(screen.getByText('No items')).toBeInTheDocument();
    expect(screen.getByText('Network timeout')).toBeInTheDocument();
    expect(screen.getByText('strong candidate')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Retry'));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it('validates Login form inputs on submit', async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <ThemeProvider>
          <ToastProvider>
            <MemoryRouter>
              <LoginPage />
            </MemoryRouter>
          </ToastProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    const submitBtn = screen.getByRole('button', { name: /Sign In/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/Enter a valid email address/i)).toBeInTheDocument();
      expect(screen.getByText(/Password is required/i)).toBeInTheDocument();
    });
  });
});
