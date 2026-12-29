import api from './client';

// Long lists come one page at a time; the server sends the total in a header.
const page = (res) => ({ items: res.data, total: Number(res.headers['x-total-count'] ?? res.data.length) });

export const getPage = async (url, params = {}) => page(await api.get(url, { params }));
export const postPage = async (url, body, params = {}) => page(await api.post(url, body, { params }));
