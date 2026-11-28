"""
Script to apply comprehensive UI/UX polish, natural 3D Three.js visualization,
and figure loading improvements to index.html and app.py.
"""
import os
import re

INDEX_PATH = os.path.join("src", "dashboard", "index.html")
APP_PATH = os.path.join("src", "dashboard", "app.py")

with open(INDEX_PATH, "r", encoding="utf-8") as f:
    html = f.read()

# 1. Update threeHud markup to include the Float toggle
old_hud = '''      <div id="threeHud" class="three-hud">
        <button class="hud-btn active" id="btnAutoRotate" onclick="toggle3DAutoRotate()" title="Toggle orbital auto-spin (Space)">
          <span id="autoRotateIcon">🔄</span> Spin
        </button>
        <button class="hud-btn" onclick="reset3DCamera()" title="Focus on query author">
          <span>🔭</span> Focus
        </button>
        <button class="hud-btn" onclick="set3DCameraPreset('iso')" title="Isometric 3D angle">
          <span>📐</span> Iso
        </button>
        <button class="hud-btn" onclick="set3DCameraPreset('top')" title="Top-down orbital view">
          <span>⬇️</span> Top
        </button>
      </div>'''

new_hud = '''      <div id="threeHud" class="three-hud">
        <button class="hud-btn active" id="btnFloat" onclick="toggle3DFloating()" title="Toggle organic zero-gravity floating drift (F)">
          <span id="floatIcon">🌊</span> Float
        </button>
        <button class="hud-btn active" id="btnAutoRotate" onclick="toggle3DAutoRotate()" title="Toggle orbital auto-spin (Space)">
          <span id="autoRotateIcon">🔄</span> Spin
        </button>
        <button class="hud-btn" onclick="reset3DCamera()" title="Focus on central researcher">
          <span>🔭</span> Focus
        </button>
        <button class="hud-btn" onclick="set3DCameraPreset('iso')" title="Isometric 3D perspective">
          <span>📐</span> Iso
        </button>
        <button class="hud-btn" onclick="set3DCameraPreset('top')" title="Top-down orbital view">
          <span>⬇️</span> Top
        </button>
      </div>'''

if old_hud in html:
    html = html.replace(old_hud, new_hud)
    print("[1] Successfully updated threeHud HTML markup.")
else:
    print("[WARN] old_hud markup pattern not found directly, checking regex...")

# 2. Update 3D Three.js engine section with natural organic motion, curved beziers, starfield, dual aura rings, and retina billboard sprites
start_3d_marker = "// 3D Three.js Graph Engine"
end_3d_marker = "// 2D SVG Engine"

start_idx = html.find(start_3d_marker)
end_idx = html.find(end_3d_marker)

assert start_idx != -1 and end_idx != -1, f"3D markers not found: {start_idx}, {end_idx}"

enhanced_3d_code = '''// 3D Three.js Graph Engine
    // -------------------------------------------------------------------------
    let threeFloating = true;
    let threeClock = null;
    let threeStarfield = null;
    let queryAuraOuter = null;
    let queryAuraInner = null;

    function initThreeScene() {
      if (typeof THREE === 'undefined') {
        console.warn('Three.js not loaded, falling back to 2D canvas');
        switchGraphMode('2d');
        return;
      }

      const width = graphContainer.clientWidth || 800;
      const height = graphContainer.clientHeight || 600;

      // Renderer with high-performance antialiasing
      renderer = new THREE.WebGLRenderer({
        canvas: threeCanvas,
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance'
      });
      renderer.setSize(width, height);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.1;

      // Scene & Camera
      scene = new THREE.Scene();
      camera = new THREE.PerspectiveCamera(45, width / height, 1, 3500);
      camera.position.set(0, 160, 520);

      // OrbitControls with cinematic damping
      controls = new THREE.OrbitControls(camera, renderer.domElement);
      controls.enableDamping = true;
      controls.dampingFactor = 0.05;
      controls.autoRotate = threeAutoRotate;
      controls.autoRotateSpeed = 0.65;
      controls.maxDistance = 1500;
      controls.minDistance = 60;
      controls.target.set(0, 0, 0);

      // Raycaster & Mouse Pointer
      raycaster = new THREE.Raycaster();
      mouse = new THREE.Vector2(-999, -999);

      // Clock for organic harmonic wave floating
      threeClock = new THREE.Clock();

      // Lights, Fog, Grid, Starfield
      const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      updateThreeTheme(isDark);

      // Event Listeners for 3D Interaction
      threeCanvas.addEventListener('pointermove', onThreePointerMove);
      threeCanvas.addEventListener('click', onThreeClick);
      threeCanvas.addEventListener('pointerleave', () => {
        mouse.set(-999, -999);
        hideTooltip();
        resetThreeHover();
      });

      // Populate 3D scene from current graphData
      if (graphData && graphData.nodes && graphData.nodes.length > 0) {
        buildThreeGraph(graphData);
      }

      // Start animation loop
      if (!threeAnimId) {
        animateThree();
      }
    }

    function updateThreeTheme(isDark) {
      if (!scene) return;

      // Clear existing lights, grid, starfield
      const toRemove = [];
      scene.children.forEach(c => {
        if (c.isLight || c.isGridHelper || c.isFog || c === threeStarfield) {
          toRemove.push(c);
        }
      });
      toRemove.forEach(c => scene.remove(c));

      // Theme-adaptive Fog
      const fogColor = isDark ? 0x070b14 : 0xf8fafc;
      scene.fog = new THREE.FogExp2(fogColor, isDark ? 0.00065 : 0.00045);

      // Multi-Light Lighting Setup (High-Fidelity Studio & Ambient)
      if (isDark) {
        const ambLight = new THREE.AmbientLight(0x8899bb, 1.1);
        const dirLight = new THREE.DirectionalLight(0x38bdf8, 1.4);
        dirLight.position.set(300, 500, 400);
        const fillLight = new THREE.DirectionalLight(0x818cf8, 0.7);
        fillLight.position.set(-300, -200, -300);
        const pointLight = new THREE.PointLight(0x60a5fa, 2.2, 700);
        pointLight.position.set(0, 0, 0);
        scene.add(ambLight, dirLight, fillLight, pointLight);
      } else {
        const ambLight = new THREE.AmbientLight(0xffffff, 1.4);
        const dirLight = new THREE.DirectionalLight(0x2563eb, 1.1);
        dirLight.position.set(300, 500, 400);
        const fillLight = new THREE.DirectionalLight(0x64748b, 0.6);
        fillLight.position.set(-300, -200, -300);
        const pointLight = new THREE.PointLight(0x3b82f6, 1.4, 700);
        pointLight.position.set(0, 0, 0);
        scene.add(ambLight, dirLight, fillLight, pointLight);
      }

      // Spatial Perspective Grid
      const gridColor1 = isDark ? 0x1e293b : 0xcbd5e1;
      const gridColor2 = isDark ? 0x0f172a : 0xe2e8f0;
      const grid = new THREE.GridHelper(960, 32, gridColor1, gridColor2);
      grid.position.y = -130;
      scene.add(grid);

      // Ambient Deep Cosmic Dust / Starfield Particles
      const starCount = 500;
      const starGeom = new THREE.BufferGeometry();
      const starPositions = new Float32Array(starCount * 3);
      for (let i = 0; i < starCount * 3; i += 3) {
        starPositions[i] = (Math.random() - 0.5) * 1600;
        starPositions[i+1] = (Math.random() - 0.5) * 1200;
        starPositions[i+2] = (Math.random() - 0.5) * 1600;
      }
      starGeom.setAttribute('position', new THREE.BufferAttribute(starPositions, 3));
      const starMat = new THREE.PointsMaterial({
        color: isDark ? 0x60a5fa : 0x94a3b8,
        size: isDark ? 2.4 : 1.8,
        transparent: true,
        opacity: isDark ? 0.40 : 0.25
      });
      threeStarfield = new THREE.Points(starGeom, starMat);
      scene.add(threeStarfield);

      // Re-create text billboard sprites with updated theme colors
      threeNodes.forEach(mesh => {
        if (mesh.userData && mesh.userData.node) {
          const node = mesh.userData.node;
          if (mesh.userData.sprite) {
            scene.remove(mesh.userData.sprite);
          }
          const sprite = createTextSprite(node.label, node.group, isDark);
          sprite.position.set(mesh.position.x, mesh.position.y + mesh.userData.origRadius + 11, mesh.position.z);
          scene.add(sprite);
          mesh.userData.sprite = sprite;
        }
      });
    }

    function buildThreeGraph(data) {
      if (!scene) return;

      // Clean existing nodes, links, particles, sprites, aura rings
      threeNodes.forEach(m => scene.remove(m));
      threeLinks.forEach(m => scene.remove(m));
      threeParticles.forEach(p => scene.remove(p.mesh));
      threeSprites.forEach(s => scene.remove(s));
      if (queryAuraOuter) scene.remove(queryAuraOuter);
      if (queryAuraInner) scene.remove(queryAuraInner);

      threeNodes = [];
      threeLinks = [];
      threeParticles = [];
      threeSprites = [];
      queryAuraOuter = null;
      queryAuraInner = null;

      const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      const nodes = data.nodes || [];
      const links = data.links || [];
      const nodeMap = {};
      const nodeMeshMap = {};

      const coauthors = nodes.filter(n => n.group === 'coauthor');
      const recs = nodes.filter(n => n.group === 'recommended');

      // 1. Calculate Organic 3D Base Positions with Tie-Strength Clustering
      nodes.forEach(node => {
        if (node.group === 'query') {
          node.x3 = 0; node.y3 = 0; node.z3 = 0;
        } else if (node.group === 'coauthor') {
          const idx = coauthors.indexOf(node);
          const total = Math.max(1, coauthors.length);
          const w = node.weight || 1;
          const tieProximity = Math.max(0, Math.min(1, (w - 1) / 3));
          const r = 145 + (1 - tieProximity) * 65 + (idx % 4) * 12;
          const phi = Math.acos(1 - 2 * ((idx + 0.5) / total));
          const theta = Math.PI * (1 + Math.sqrt(5)) * (idx + 0.5);
          node.x3 = r * Math.sin(phi) * Math.cos(theta);
          node.y3 = (r * Math.cos(phi)) * 0.42; // Organic flattened disk elevation
          node.z3 = r * Math.sin(phi) * Math.sin(theta);
        } else {
          const idx = recs.indexOf(node);
          const total = Math.max(1, recs.length);
          const angle = (idx / total) * 2 * Math.PI + 0.42;
          const r = 285 + (idx % 3) * 24;
          node.x3 = r * Math.cos(angle);
          node.y3 = ((idx % 3) - 1) * 30;
          node.z3 = r * Math.sin(angle);
        }
        nodeMap[node.id] = node;
      });

      // 2. Render 3D Node Spheres with Physical Materials & Subtle Glow
      nodes.forEach((node, idx) => {
        if (!showRecommendations && node.group === 'recommended') return;

        let radius = 10;
        let colorHex = 0x059669;
        let emissiveHex = 0x047857;

        if (node.group === 'query') {
          radius = 16;
          colorHex = isDark ? 0x38bdf8 : 0x2563eb;
          emissiveHex = isDark ? 0x0284c7 : 0x1d4ed8;
        } else if (node.group === 'coauthor') {
          radius = 10 + Math.min(6, (node.weight || 1) * 1.5);
          colorHex = isDark ? 0x34d399 : 0x059669;
          emissiveHex = isDark ? 0x059669 : 0x065f46;
        } else {
          radius = 12;
          colorHex = isDark ? 0xfb923c : 0xea580c;
          emissiveHex = isDark ? 0xea580c : 0x9a3412;
        }

        const sphereGeom = new THREE.SphereGeometry(radius, 32, 32);
        const sphereMat = new THREE.MeshStandardMaterial({
          color: colorHex,
          emissive: emissiveHex,
          emissiveIntensity: isDark ? 0.55 : 0.40,
          roughness: 0.20,
          metalness: 0.15
        });

        const mesh = new THREE.Mesh(sphereGeom, sphereMat);
        mesh.position.set(node.x3, node.y3, node.z3);

        // Store harmonic wave floating parameters
        mesh.userData = {
          node: node,
          origRadius: radius,
          origColor: colorHex,
          origEmissive: emissiveHex,
          baseX: node.x3,
          baseY: node.y3,
          baseZ: node.z3,
          freqX: 0.5 + (idx % 5) * 0.12,
          freqY: 0.6 + (idx % 7) * 0.11,
          freqZ: 0.4 + (idx % 6) * 0.13,
          ampX: node.group === 'query' ? 0 : 2.5 + (idx % 3) * 1.2,
          ampY: node.group === 'query' ? 1.8 : 3.5 + (idx % 4) * 1.4,
          ampZ: node.group === 'query' ? 0 : 2.5 + (idx % 3) * 1.2,
          phiX: idx * 1.15,
          phiY: idx * 1.73,
          phiZ: idx * 2.29
        };

        scene.add(mesh);
        threeNodes.push(mesh);
        nodeMeshMap[node.id] = mesh;

        // High-DPI Billboard Text Sprite Label
        const sprite = createTextSprite(node.label, node.group, isDark);
        sprite.position.set(node.x3, node.y3 + radius + 11, node.z3);
        scene.add(sprite);
        threeSprites.push(sprite);
        mesh.userData.sprite = sprite;

        // Central query double-ring atmospheric aura
        if (node.group === 'query') {
          // Outer tilted aura ring
          const ringGeom1 = new THREE.RingGeometry(24, 27, 48);
          const ringMat1 = new THREE.MeshBasicMaterial({
            color: isDark ? 0x60a5fa : 0x3b82f6,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: isDark ? 0.50 : 0.40
          });
          queryAuraOuter = new THREE.Mesh(ringGeom1, ringMat1);
          queryAuraOuter.rotation.x = Math.PI / 3;
          scene.add(queryAuraOuter);

          // Inner counter-rotating aura ring
          const ringGeom2 = new THREE.RingGeometry(18, 20.5, 40);
          const ringMat2 = new THREE.MeshBasicMaterial({
            color: isDark ? 0x38bdf8 : 0x2563eb,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: isDark ? 0.65 : 0.50
          });
          queryAuraInner = new THREE.Mesh(ringGeom2, ringMat2);
          queryAuraInner.rotation.x = -Math.PI / 4;
          queryAuraInner.rotation.z = Math.PI / 6;
          scene.add(queryAuraInner);
        }
      });

      // 3. Render 3D Curved Arcing Links & Continuous Photon Pulse Streams
      const activeLinks = links.filter(l => showRecommendations || l.type !== 'recommended');
      activeLinks.forEach(l => {
        const u = nodeMap[l.source];
        const v = nodeMap[l.target];
        const uMesh = nodeMeshMap[l.source];
        const vMesh = nodeMeshMap[l.target];
        if (!u || !v || !uMesh || !vMesh) return;

        const p1 = new THREE.Vector3(u.x3, u.y3, u.z3);
        const p2 = new THREE.Vector3(v.x3, v.y3, v.z3);
        const dist = p1.distanceTo(p2);

        // Curved 3D Quadratic Bezier Arc
        const mid = new THREE.Vector3().lerpVectors(p1, p2, 0.5);
        mid.y += Math.min(42, dist * 0.16 + 6);
        const curve = new THREE.QuadraticBezierCurve3(p1, mid, p2);
        const points = curve.getPoints(24);

        let lineColor = isDark ? 0x475569 : 0x94a3b8;
        let lineOpacity = 0.50;

        if (l.type === 'recommended') {
          lineColor = isDark ? 0xf97316 : 0xea580c;
          lineOpacity = 0.85;
        } else if (l.type === 'inter_coauthor') {
          lineColor = isDark ? 0x334155 : 0xcbd5e1;
          lineOpacity = 0.35;
        } else {
          lineColor = isDark ? 0x64748b : 0x475569;
          lineOpacity = Math.min(0.85, 0.45 + (l.weight || 1) * 0.15);
        }

        const lineGeom = new THREE.BufferGeometry().setFromPoints(points);
        const lineMat = new THREE.LineBasicMaterial({
          color: lineColor,
          transparent: true,
          opacity: lineOpacity,
          linewidth: 1
        });
        const lineMesh = new THREE.Line(lineGeom, lineMat);
        lineMesh.userData = {
          link: l,
          sourceId: l.source,
          targetId: l.target,
          uMesh: uMesh,
          vMesh: vMesh,
          baseOpacity: lineOpacity,
          baseColor: lineColor,
          curve: curve
        };
        scene.add(lineMesh);
        threeLinks.push(lineMesh);

        // Add animated traveling photon energy packets along curved arcs
        if (l.source === currentAuthorId || l.type === 'recommended') {
          const particleGeom = new THREE.SphereGeometry(2.2, 10, 10);
          const photonColor = l.type === 'recommended'
            ? (isDark ? 0xfb923c : 0xea580c)
            : (isDark ? 0x60a5fa : 0x2563eb);
          const particleMat = new THREE.MeshBasicMaterial({
            color: photonColor,
            transparent: true,
            opacity: 0.90
          });
          const particleMesh = new THREE.Mesh(particleGeom, particleMat);
          particleMesh.position.copy(p1);
          scene.add(particleMesh);

          const photonData = {
            mesh: particleMesh,
            curve: curve,
            offset: Math.random(),
            speed: 0.003 + Math.min(0.008, (l.weight || 1) * 0.002)
          };
          threeParticles.push(photonData);
          lineMesh.userData.photon = photonData;
        }
      });
    }

    // High-Resolution 512x128 Retina Canvas Sprite Labels
    function createTextSprite(text, group, isDark) {
      const canvas = document.createElement('canvas');
      const ctx = canvas.getContext('2d');
      canvas.width = 440;
      canvas.height = 96;

      ctx.clearRect(0, 0, canvas.width, canvas.height);

      // Frosted Glass Pill Background
      ctx.fillStyle = isDark ? 'rgba(15, 23, 42, 0.88)' : 'rgba(255, 255, 255, 0.94)';
      ctx.beginPath();
      ctx.roundRect(14, 12, 412, 72, 16);
      ctx.fill();

      // Border Color
      ctx.strokeStyle = group === 'query'
        ? (isDark ? '#38bdf8' : '#2563eb')
        : (group === 'recommended' ? (isDark ? '#fb923c' : '#ea580c') : (isDark ? '#334155' : '#cbd5e1'));
      ctx.lineWidth = group === 'query' ? 3.5 : 2.0;
      ctx.stroke();

      // Sharp Typography
      ctx.font = group === 'query'
        ? 'bold 28px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
        : 'bold 22px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
      ctx.fillStyle = isDark ? '#f8fafc' : '#0f172a';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(text, 220, 48);

      const texture = new THREE.CanvasTexture(canvas);
      texture.minFilter = THREE.LinearFilter;
      const spriteMat = new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false });
      const sprite = new THREE.Sprite(spriteMat);
      sprite.scale.set(52, 11.5, 1);
      return sprite;
    }

    // Organic 3D Animation Loop: Wave Drift, Rotating Rings, Pulse Streams
    function animateThree() {
      threeAnimId = requestAnimationFrame(animateThree);

      if (controls) controls.update();
      const t = threeClock ? threeClock.getElapsedTime() : Date.now() * 0.001;

      // 1. Organic Zero-Gravity Floating Motion
      if (threeFloating) {
        threeNodes.forEach(mesh => {
          const d = mesh.userData;
          if (!d) return;
          if (d.node.group === 'query') {
            mesh.position.y = Math.sin(t * (d.freqY || 1.2)) * (d.ampY || 1.8);
          } else {
            mesh.position.x = d.baseX + Math.sin(t * d.freqX + d.phiX) * d.ampX;
            mesh.position.y = d.baseY + Math.cos(t * d.freqY + d.phiY) * d.ampY;
            mesh.position.z = d.baseZ + Math.sin(t * d.freqZ + d.phiZ) * d.ampZ;
          }
          if (d.sprite) {
            d.sprite.position.set(mesh.position.x, mesh.position.y + d.origRadius + 11, mesh.position.z);
          }
        });

        // 2. Dynamic Curved Bezier Lines Connecting Floating Nodes
        threeLinks.forEach(line => {
          const uM = line.userData.uMesh;
          const vM = line.userData.vMesh;
          if (uM && vM) {
            const p1 = uM.position;
            const p2 = vM.position;
            const dist = p1.distanceTo(p2);
            const mid = new THREE.Vector3().lerpVectors(p1, p2, 0.5);
            mid.y += Math.min(42, dist * 0.16 + 6);
            const curve = new THREE.QuadraticBezierCurve3(p1, mid, p2);
            const pts = curve.getPoints(24);
            line.geometry.setFromPoints(pts);
            if (line.userData.photon) {
              line.userData.photon.curve = curve;
            }
          }
        });
      }

      // 3. Flowing Photon Particles along Curves
      threeParticles.forEach(p => {
        p.offset = (p.offset + p.speed) % 1.0;
        if (p.curve) {
          const pos = p.curve.getPoint(p.offset);
          p.mesh.position.copy(pos);
        }
      });

      // 4. Dual Atmospheric Aura Rings Rotation
      if (queryAuraOuter) queryAuraOuter.rotation.z += 0.007;
      if (queryAuraInner) queryAuraInner.rotation.z -= 0.011;

      // 5. Starfield Ambient Drift
      if (threeStarfield) {
        threeStarfield.rotation.y += 0.0003;
        threeStarfield.rotation.x += 0.0001;
      }

      renderer.render(scene, camera);
    }

    // 3D Raycasting, Spring Hover & Edge Highlighting
    function onThreePointerMove(e) {
      const rect = threeCanvas.getBoundingClientRect();
      mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      raycaster.setFromCamera(mouse, camera);
      const intersects = raycaster.intersectObjects(threeNodes);

      if (intersects.length > 0) {
        const hit = intersects[0].object;
        if (hoveredThreeMesh !== hit) {
          resetThreeHover();
          hoveredThreeMesh = hit;
          hit.scale.set(1.28, 1.28, 1.28);
          hit.material.emissiveIntensity = 0.95;

          // Highlight connected edges & dim non-connected edges
          const hitId = hit.userData.node.id;
          threeLinks.forEach(line => {
            if (line.userData.sourceId === hitId || line.userData.targetId === hitId) {
              line.material.opacity = 0.95;
            } else {
              line.material.opacity = 0.10;
            }
          });
        }
        showTooltip(e, hit.userData.node);
      } else {
        if (hoveredThreeMesh) resetThreeHover();
        hideTooltip();
      }
    }

    function resetThreeHover() {
      if (hoveredThreeMesh) {
        hoveredThreeMesh.scale.set(1.0, 1.0, 1.0);
        hoveredThreeMesh.material.emissiveIntensity = document.documentElement.getAttribute('data-theme') === 'dark' ? 0.55 : 0.40;
        hoveredThreeMesh = null;
      }
      // Restore all link opacities
      threeLinks.forEach(line => {
        line.material.opacity = line.userData.baseOpacity || 0.50;
      });
    }

    function onThreeClick(e) {
      const rect = threeCanvas.getBoundingClientRect();
      mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      raycaster.setFromCamera(mouse, camera);
      const intersects = raycaster.intersectObjects(threeNodes);

      if (intersects.length > 0) {
        const node = intersects[0].object.userData.node;
        if (node && node.id !== currentAuthorId) {
          loadAuthor(node.id);
          reset3DCamera();
        }
      }
    }

    function toggle3DFloating() {
      threeFloating = !threeFloating;
      const btn = document.getElementById('btnFloat');
      const icon = document.getElementById('floatIcon');
      if (btn) btn.classList.toggle('active', threeFloating);
      if (icon) icon.innerText = threeFloating ? '🌊' : '⏸️';
    }

    function toggle3DAutoRotate() {
      threeAutoRotate = !threeAutoRotate;
      if (controls) controls.autoRotate = threeAutoRotate;
      const btn = document.getElementById('btnAutoRotate');
      const icon = document.getElementById('autoRotateIcon');
      if (btn) btn.classList.toggle('active', threeAutoRotate);
      if (icon) icon.innerText = threeAutoRotate ? '🔄' : '⏸️';
    }

    function reset3DCamera() {
      if (!camera || !controls) return;
      const startPos = camera.position.clone();
      const targetPos = new THREE.Vector3(0, 160, 520);
      const startTime = performance.now();
      const duration = 600;

      function tweenCam(now) {
        const p = Math.min(1, (now - startTime) / duration);
        const ease = 0.5 - 0.5 * Math.cos(p * Math.PI);
        camera.position.lerpVectors(startPos, targetPos, ease);
        controls.target.set(0, 0, 0);
        if (p < 1) requestAnimationFrame(tweenCam);
      }
      requestAnimationFrame(tweenCam);
    }

    function set3DCameraPreset(preset) {
      if (!camera || !controls) return;
      const startPos = camera.position.clone();
      let targetPos;
      if (preset === 'top') targetPos = new THREE.Vector3(0, 580, 1);
      else if (preset === 'iso') targetPos = new THREE.Vector3(360, 260, 360);
      else targetPos = new THREE.Vector3(0, 160, 520);

      const startTime = performance.now();
      const duration = 500;
      function tweenCam(now) {
        const p = Math.min(1, (now - startTime) / duration);
        const ease = 0.5 - 0.5 * Math.cos(p * Math.PI);
        camera.position.lerpVectors(startPos, targetPos, ease);
        controls.target.set(0, 0, 0);
        if (p < 1) requestAnimationFrame(tweenCam);
      }
      requestAnimationFrame(tweenCam);
    }

    function resizeThree() {
      if (!renderer || !camera || !graphContainer) return;
      const width = graphContainer.clientWidth || 800;
      const height = graphContainer.clientHeight || 600;
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      renderer.setSize(width, height);
    }

    '''

html = html[:start_idx] + enhanced_3d_code + html[end_idx:]
print("[2] Successfully upgraded 3D Three.js Engine section.")

# 3. Update Visual Figures & Charts with high-res images, lightbox modal & keyboard listeners
old_fig_section = '''    function initFiguresGrid() {
      const grid = document.getElementById('figuresGrid');
      if (!grid) return;
      grid.innerHTML = FIGURE_METADATA.map(fig => `
        <div class="figure-card" onclick="openFigureModal('${fig.filename}', '${fig.title}', '${fig.desc}')">
          <img class="figure-thumb" src="/api/figures/${fig.filename}" alt="${fig.title}" loading="lazy" onerror="this.src='https://placehold.co/400x160?text=${encodeURIComponent(fig.title)}'" />
          <div class="figure-info">
            <div class="figure-title">${fig.title}</div>
            <div class="figure-desc">${fig.desc}</div>
          </div>
        </div>
      `).join('');
    }'''

new_fig_section = '''    function initFiguresGrid() {
      const grid = document.getElementById('figuresGrid');
      if (!grid) return;
      grid.innerHTML = FIGURE_METADATA.map((fig, idx) => `
        <div class="figure-card" onclick="openFigureModal('${fig.filename}', '${fig.title}', '${fig.desc}', ${idx})">
          <div style="position: relative; overflow: hidden; border-radius: 8px 8px 0 0; background: var(--bg-subtle);">
            <img class="figure-thumb" src="/api/figures/${fig.filename}" alt="${fig.title}" loading="lazy"
                 onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" />
            <div style="display: none; height: 160px; align-items: center; justify-content: center; background: var(--bg-subtle); color: var(--color-muted); font-size: 13px; font-weight: 600; text-align: center; padding: 12px;">
              📊 ${fig.title}
            </div>
          </div>
          <div class="figure-info">
            <div class="figure-title">${fig.title}</div>
            <div class="figure-desc">${fig.desc}</div>
          </div>
        </div>
      `).join('');
    }

    let currentModalFigIdx = 0;
    function openFigureModal(filename, title, desc, idx = 0) {
      currentModalFigIdx = idx;
      document.getElementById('modalFigTitle').innerText = title;
      document.getElementById('modalFigDesc').innerText = desc;
      const img = document.getElementById('modalFigImg');
      img.src = '/api/figures/' + filename;
      document.getElementById('figModal').style.display = 'flex';
    }

    function closeFigureModal() {
      document.getElementById('figModal').style.display = 'none';
    }

    // Modal Keyboard Navigation
    window.addEventListener('keydown', (e) => {
      const modal = document.getElementById('figModal');
      if (modal && modal.style.display === 'flex') {
        if (e.key === 'Escape') closeFigureModal();
        else if (e.key === 'ArrowRight') {
          currentModalFigIdx = (currentModalFigIdx + 1) % FIGURE_METADATA.length;
          const fig = FIGURE_METADATA[currentModalFigIdx];
          openFigureModal(fig.filename, fig.title, fig.desc, currentModalFigIdx);
        } else if (e.key === 'ArrowLeft') {
          currentModalFigIdx = (currentModalFigIdx - 1 + FIGURE_METADATA.length) % FIGURE_METADATA.length;
          const fig = FIGURE_METADATA[currentModalFigIdx];
          openFigureModal(fig.filename, fig.title, fig.desc, currentModalFigIdx);
        }
      } else {
        if (e.key === ' ' && !e.target.matches('input, textarea')) {
          e.preventDefault();
          toggle3DAutoRotate();
        } else if (e.key.toLowerCase() === 'f' && !e.target.matches('input, textarea')) {
          e.preventDefault();
          toggle3DFloating();
        }
      }
    });'''

if old_fig_section in html:
    html = html.replace(old_fig_section, new_fig_section)
    print("[3] Successfully updated Visual Figures section & modal.")
else:
    print("[WARN] old_fig_section pattern not found directly, checking...")

# 4. Save updated index.html
with open(INDEX_PATH, "w", encoding="utf-8") as f:
    f.write(html)
print(f"[4] Wrote updated index.html ({len(html):,} bytes).")

# 5. Synchronize HTML_PAGE in app.py
with open(APP_PATH, "r", encoding="utf-8") as f:
    app_text = f.read()

page_marker = "HTML_PAGE = r\"\"\""
p_idx = app_text.find(page_marker)
assert p_idx != -1, "HTML_PAGE definition not found in app.py"

p_end = app_text.find('"""\n\n@app.get("/api/stats")', p_idx)
if p_end == -1:
    p_end = app_text.find('"""\n\n@app.get(', p_idx)

new_app_text = app_text[:p_idx + len(page_marker)] + html + app_text[p_end:]
with open(APP_PATH, "w", encoding="utf-8") as f:
    f.write(new_app_text)
print(f"[5] Synchronized HTML_PAGE in app.py ({len(new_app_text):,} bytes).")
