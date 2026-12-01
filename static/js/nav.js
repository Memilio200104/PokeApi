// Reglas de navegación con las flechas.

/**
 * ¿Se puede ir del Pokémon actual a currentId + delta?
 * El #0 (Pokémon personalizado) es válido: desde él se avanza a Bulbasaur,
 * pero desde Bulbasaur no se retrocede al #0 (solo se llega buscándolo por nombre).
 */
export function canStep(currentId, delta, isLoading) {
    if (isLoading || currentId === null) return false;
    return currentId + delta >= 1;
}
