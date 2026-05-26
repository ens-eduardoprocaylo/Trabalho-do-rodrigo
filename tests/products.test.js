const request = require('supertest');
const app = require('../src/app');

describe('Produtos', () => {

  it('criar produto', async () => {
    const res = await request(app)
      .post('/products')
      .send({ name: 'Teclado', quantity: 10 });

    expect(res.statusCode).toBe(201);
  });

  it('listar produtos', async () => {
    const res = await request(app).get('/products');

    expect(res.statusCode).toBe(200);
  });

  it('erro ao criar inválido', async () => {
    const res = await request(app).post('/products').send({});
    expect(res.statusCode).toBe(400);
  });

});