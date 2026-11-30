import { describe, it, expect, vi } from 'vitest';
import { calcularDesconto } from '../src/desconto';

describe('calcularDesconto', () => {
  it.each([[100, 0], [100.01, 10]])('subtotal %d dá %d', (s, d) => {
    expect(calcularDesconto(s)).toBe(d);
  });
  it('usa relógio controlado', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-02-01'));
    expect(Date.now()).toBe(new Date('2026-02-01').getTime());
  });
  it('arrow de uma expressão', () => expect(calcularDesconto(0)).toBe(0));
});
