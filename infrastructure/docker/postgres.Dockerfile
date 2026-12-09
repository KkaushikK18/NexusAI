FROM postgres:17-alpine AS build
RUN apk add --no-cache build-base git
RUN git clone --depth 1 --branch v0.8.2 https://github.com/pgvector/pgvector.git /vector
RUN make -C /vector OPTFLAGS="" with_llvm=no && make -C /vector with_llvm=no DESTDIR=/out install

FROM postgres:17-alpine
COPY --from=build /out/ /

