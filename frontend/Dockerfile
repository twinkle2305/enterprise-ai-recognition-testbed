FROM node:20-alpine

WORKDIR /app
COPY package.json ./
RUN npm install

COPY . .

EXPOSE 5173
# dev server with the API proxied to the backend container
ENV VITE_API_TARGET=http://backend:8000
CMD ["npm", "run", "dev"]
