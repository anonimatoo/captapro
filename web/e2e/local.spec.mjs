import { expect, test } from '@playwright/test';
import { existsSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';

test('primeiro acesso, importação, busca, revisão e layout móvel', async ({ page }) => {
  const failures = [];
  page.on('pageerror', error => failures.push(error.message));
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Configurar administrador' })).toBeVisible();
  await page.getByLabel('Senha').fill('senha local de teste');
  await page.getByRole('button', { name: 'Criar senha e entrar' }).click();
  await expect(page.getByText('Sua base imobiliária está vazia')).toBeVisible();
  const screenshotDir = process.env.CAPTA_SCREENSHOTS;
  if (screenshotDir) {
    if (!existsSync(screenshotDir)) mkdirSync(screenshotDir, { recursive: true });
    await page.screenshot({ path: join(screenshotDir, 'painel-desktop.png'), fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: join(screenshotDir, 'painel-mobile.png'), fullPage: true });
    await page.setViewportSize({ width: 1440, height: 900 });
  }
  await page.getByRole('button', { name: 'Importar anúncios' }).click();
  await page.getByLabel('Fonte', { exact: true }).fill('Arquivo de teste');
  await page.getByLabel('Referência da autorização').fill('Fixture de teste');
  await page.getByLabel('Arquivo CSV ou HTML').setInputFiles({
    name: 'teste.csv', mimeType: 'text/csv',
    buffer: Buffer.from('url;titulo;uf;cidade;bairro;tipo;finalidade;preco;descricao\nhttps://example.test/a;Apartamento de teste;SP;São Vicente;Itararé;Apartamento;Venda;500000;sou o proprietário'),
  });
  await page.getByRole('button', { name: 'Importar arquivo' }).click();
  await expect(page.getByRole('status')).toHaveText('1 novos anúncios e 0 registros atualizados.');
  await page.getByRole('button', { name: 'Anúncios', exact: true }).click();
  await page.getByLabel('Buscar imóveis').fill('sao vicente');
  await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  await page.getByRole('button', { name: /Apartamento de teste/ }).click();
  const detail = page.getByRole('dialog');
  await expect(detail).toBeVisible();
  await detail.getByRole('button', { name: 'Adicionar aos favoritos' }).click();
  await expect(detail.getByRole('button', { name: 'Retirar dos favoritos' })).toBeVisible();
  await detail.getByRole('combobox', { name: 'Classificação', exact: true }).selectOption('PROPRIETARIO_VERIFICADO');
  await detail.getByLabel('Justificativa').fill('Revisão automatizada de teste');
  await detail.getByLabel('Referência da verificação de identidade').fill('Identidade de teste');
  await detail.getByLabel('Referência da comprovação de titularidade').fill('Titularidade de teste');
  await detail.getByRole('button', { name: 'Registrar revisão' }).click();
  await expect(detail.getByText('Revisões anteriores')).toBeVisible();
  await detail.getByRole('button', { name: 'Fechar ficha' }).click();
  await page.getByRole('button', { name: 'Mapa', exact: true }).click();
  await page.getByRole('button', { name: 'SP · 1 anúncios' }).click();
  await expect(page.getByRole('combobox', { name: 'UF', exact: true })).toHaveValue('SP');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Alternar menu' }).click();
  await page.getByRole('button', { name: 'Início', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Bem-vindo ao painel' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  expect(failures).toEqual([]);
});
