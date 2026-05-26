const express = require('express');
const path = require('path');

const app = express();

app.use(express.json());
app.use(express.static(path.join(__dirname, '../public')));

const productRoutes = require('./routes/products');
app.use('/products', productRoutes);

module.exports = app;