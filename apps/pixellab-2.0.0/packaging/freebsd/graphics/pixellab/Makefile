# Port do PixelLab para a árvore de ports do FreeBSD.
#
# Uso (sem publicar o tarball): copie esta pasta para /usr/ports/graphics/pixellab,
# coloque pixellab-2.0.0.tar.gz em /usr/ports/distfiles e rode:
#     make makesum && make install clean

PORTNAME=	pixellab
DISTVERSION=	2.0.0
CATEGORIES=	graphics python
MASTER_SITES=	LOCAL

MAINTAINER=	pixellab@example.org
COMMENT=	Image editor, photo developer, infinite board and image creator
WWW=		https://github.com/pixellab/pixellab

LICENSE=	MIT

RUN_DEPENDS=	${PYTHON_PKGNAMEPREFIX}qt5-pyqt>=5.9:devel/py-qt5-pyqt@${PY_FLAVOR} \
		${PYTHON_PKGNAMEPREFIX}numpy>0:math/py-numpy@${PY_FLAVOR} \
		${PYTHON_PKGNAMEPREFIX}pillow>0:graphics/py-pillow@${PY_FLAVOR} \
		opencv>=4:graphics/opencv

OPTIONS_DEFINE=	HEIF PDF RAW SVG
OPTIONS_DEFAULT=	PDF SVG
HEIF_DESC=	Abrir fotos HEIC/AVIF (iPhone) com libheif
PDF_DESC=	Abrir PDF com poppler (pdftocairo)
RAW_DESC=	Revelar RAW de câmera com dcraw
SVG_DESC=	Abrir e exportar SVG com QtSvg
HEIF_RUN_DEPENDS=	libheif>0:graphics/libheif
PDF_RUN_DEPENDS=	pdftocairo:graphics/poppler-utils
RAW_RUN_DEPENDS=	dcraw:graphics/dcraw
SVG_RUN_DEPENDS=	${PYTHON_PKGNAMEPREFIX}qt5-svg>0:graphics/py-qt5-svg@${PY_FLAVOR}

USES=		desktop-file-utils python:run shared-mime-info
NO_ARCH=	yes
NO_BUILD=	yes

do-install:
	cd ${WRKSRC} && ${SH} scripts/stage.sh ${STAGEDIR} ${PREFIX}

.include <bsd.port.mk>
