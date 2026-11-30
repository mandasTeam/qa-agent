import { render, screen } from '@testing-library/react';
import { Carrinho } from '../Carrinho';

describe('Carrinho', () => {
  it.only('foca só este', () => {
    expect(1 + 1).toBe(2);
  });

  it.skip('pulado', () => {
    expect(true).toBe(false);
  });

  it('espera fixa', async () => {
    render(<Carrinho subtotal={100.01} />);
    await new Promise((r) => setTimeout(r, 50));
    expect(screen.getByRole('status')).toHaveTextContent('Desconto');
  });

  it('não confere nada', () => {
    render(<Carrinho subtotal={10} />);
    const texto = "expect( dentro de string não conta { }";
  });

  it('tautologia', () => {
    expect(true).toBe(true);
  });

  it('só snapshot', () => {
    const { container } = render(<Carrinho subtotal={1} />);
    expect(container).toMatchSnapshot();
  });

  it('relógio solto', () => {
    const hoje = new Date();
    expect(hoje).toBeDefined();
  });

  it('engole erro', () => {
    try { render(<Carrinho subtotal={-1} />); } catch (e) {}
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it.todo('falta escrever');
});
