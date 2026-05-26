const form = document.getElementById('productForm');
const list = document.getElementById('productList');

async function loadProducts() {
  const res = await fetch('/products');
  const products = await res.json();

  list.innerHTML = '';

  products.forEach(p => {
    const li = document.createElement('li');

    li.innerHTML = `
      ${p.name} (${p.quantity})
      <button onclick="deleteProduct(${p.id})">X</button>
    `;

    list.appendChild(li);
  });
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();

  const name = document.getElementById('name').value;
  const quantity = document.getElementById('quantity').value;

  await fetch('/products', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, quantity })
  });

  form.reset();
  loadProducts();
});

async function deleteProduct(id) {
  await fetch(`/products/${id}`, { method: 'DELETE' });
  loadProducts();
}

loadProducts();