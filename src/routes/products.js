const express = require('express');
const router = express.Router();
const model = require('../models/productModel');

router.get('/', (req, res) => {
  res.json(model.getAll());
});

router.post('/', (req, res) => {
  const { name, quantity } = req.body;

  if (!name || quantity == null) {
    return res.status(400).json({ error: 'Dados inválidos' });
  }

  const product = model.create({ name, quantity });
  res.status(201).json(product);
});

router.delete('/:id', (req, res) => {
  const result = model.remove(parseInt(req.params.id));

  if (!result) {
    return res.status(404).json({ error: 'Produto não encontrado' });
  }

  res.status(204).send();
});

module.exports = router;