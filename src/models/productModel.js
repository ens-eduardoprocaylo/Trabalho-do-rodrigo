let products = [];
let id = 1;

function getAll() {
  return products;
}

function create(product) {
  const newProduct = { id: id++, ...product };
  products.push(newProduct);
  return newProduct;
}

function remove(id) {
  const index = products.findIndex(p => p.id === id);
  if (index === -1) return null;
  return products.splice(index, 1);
}

module.exports = {
  getAll,
  create,
  remove
};