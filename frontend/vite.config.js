import { defineConfig } from 'vite'
export default defineConfig({base: '/ManusAsync/',server:{proxy:{'/ManusAsync/api':{target:'http://127.0.0.1:8000',rewrite:p=>p.replace(/^\/ManusAsync/,'')}}}})
